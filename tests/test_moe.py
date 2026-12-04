"""MoE-Modelle: Experten-Gewichte in den RAM (--n-cpu-moe) – Tensor-Tabelle lesen, Anzahl wählen, Startbefehl, API."""

import json
import struct

import pytest
from fastapi.testclient import TestClient

from orbwise import llamacpp
from orbwise import llm_router as router_mod
from orbwise import models as mdl
from orbwise.config import LLMConfig, ProfileConfig, ServerConfig
from orbwise.llm_memory import estimate_from_gguf, gguf_layout, moe_layers_of
from orbwise.llm_router import LLMRouter

GIB = 1024 ** 3
LAYERS = 4
ATTN = int(0.1 * GIB)     # je Schicht: Attention u. Ä. (bleibt auf der GPU)
EXPERT = int(0.3 * GIB)   # je Schicht drei Experten-Tensoren (up, down, gate) → 0,9 GiB


def write_gguf(path, moe: bool = True, ctx: int = 32768, table: int = 0):
    """GGUF mit Tensor-Tabelle; die Daten sind „sparse“ (große Datei, kaum Platz auf der Platte)."""
    def s(text):
        b = text.encode()
        return struct.pack("<Q", len(b)) + b
    arch = "qwen3moe" if moe else "qwen3"
    meta = {f"{arch}.block_count": LAYERS, f"{arch}.attention.head_count": 4, f"{arch}.attention.head_count_kv": 1,
            f"{arch}.attention.key_length": 64, f"{arch}.attention.value_length": 64, f"{arch}.context_length": ctx}
    if moe:
        meta[f"{arch}.expert_count"] = 8
    kvs = [s("general.architecture") + struct.pack("<I", 8) + s(arch)]
    kvs += [s(k) + struct.pack("<II", 4, v) for k, v in meta.items()]
    tensors, offset = ([("per_layer_token_embd.weight", table)] if table else []), 0
    for i in range(LAYERS):
        tensors.append((f"blk.{i}.attn_q.weight", ATTN))
        names = ("ffn_up_exps", "ffn_down_exps", "ffn_gate_exps") if moe else ("ffn_up", "ffn_down", "ffn_gate")
        tensors += [(f"blk.{i}.{n}.weight", EXPERT) for n in names]
    infos = b""
    for name, size in tensors:
        infos += s(name) + struct.pack("<I", 2) + struct.pack("<QQ", 1, 1) + struct.pack("<IQ", 0, offset)
        offset += size
    head = b"GGUF" + struct.pack("<IQQ", 3, len(tensors), len(kvs)) + b"".join(kvs) + infos
    head += b"\0" * (-len(head) % 32)
    with open(path, "wb") as f:
        f.write(head)
        f.seek(len(head) + offset - 1)
        f.write(b"\0")
    return path


def test_layout_finds_experts_per_layer(tmp_path):
    moe = gguf_layout([str(write_gguf(tmp_path / "moe.gguf"))])
    assert moe["layers"] == LAYERS and moe["experts"] == 8
    assert moe["expert_bytes"] == [3 * EXPERT] * LAYERS
    assert moe["total"] > LAYERS * (ATTN + 3 * EXPERT)
    dense = gguf_layout([str(write_gguf(tmp_path / "dense.gguf", moe=False))])
    assert dense["experts"] == 0 and dense["expert_bytes"] == []
    assert llamacpp.moe_layout(tmp_path / "dense.gguf") is None


def test_pick_moe_moves_just_enough_layers(tmp_path):
    gguf = write_gguf(tmp_path / "moe.gguf")
    assert llamacpp.pick_moe(gguf, 32768, vram_gb=16) == 0  # passt ganz
    # 4 GB: Platz ≈ 4·0,95 − 1 = 2,8 GiB, Modell ≈ 4 GiB → zwei Schichten Experten (je 0,9 GiB) in den RAM
    assert llamacpp.pick_moe(gguf, 32768, vram_gb=4) == 2
    assert llamacpp.pick_moe(gguf, 32768, vram_gb=4, extra_bytes=int(0.6 * GIB)) == 3  # Bildmodul braucht Platz
    assert llamacpp.pick_moe(gguf, 32768, vram_gb=1.2) is None  # passt nicht einmal ohne Experten
    assert llamacpp.pick_moe(write_gguf(tmp_path / "dense.gguf", moe=False), 32768, vram_gb=4) is None


def test_new_profile_for_a_big_moe_model_keeps_context(tmp_path, cfg):
    gguf = write_gguf(tmp_path / "Big-MoE-Q6_K.gguf")
    small_gpu = {"vram_gb": 4, "gpus": [{"vram_gb": 4}]}
    p = llamacpp.make_profile(cfg, "big", gguf, None, small_gpu, 8090)
    assert " --n-cpu-moe 2" in p["server"]["command"] and " -c 32768 " in p["server"]["command"]
    big_gpu = {"vram_gb": 24, "gpus": [{"vram_gb": 24}]}
    assert "--n-cpu-moe" not in llamacpp.make_profile(cfg, "big", gguf, None, big_gpu, 8090)["server"]["command"]
    dense = write_gguf(tmp_path / "Dense-Q6_K.gguf", moe=False)
    assert "--n-cpu-moe" not in llamacpp.make_profile(cfg, "d", dense, None, small_gpu, 8090)["server"]["command"]


def test_memory_estimate_counts_experts_in_ram(tmp_path):
    gguf = str(write_gguf(tmp_path / "moe.gguf"))
    full = estimate_from_gguf(gguf, 8192, "llama-server -m x -ngl 99")
    moved = estimate_from_gguf(gguf, 8192, "llama-server -m x -ngl 99 --n-cpu-moe 2")
    assert full["model_vram"] - moved["model_vram"] == 2 * 3 * EXPERT
    assert moved["model_ram"] == 2 * 3 * EXPERT and full["model_ram"] == 0
    assert moe_layers_of("x --n-cpu-moe 2 -c 8192") == 2 and moe_layers_of("x -c 8192") == 0


def test_ngram_table_of_qwen4_needs_no_vram(tmp_path, cfg):
    """Qwen 4: die N-Gramm-Tabelle (per_layer_token_embd) bleibt im RAM bzw. auf der Platte – sie darf weder den
    Kontext kleiner machen noch Experten in den RAM drängen."""
    table = int(3 * GIB)
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    plain = write_gguf(tmp_path / "a" / "M-Q4_K_M.gguf", table=0)
    qwen4 = write_gguf(tmp_path / "b" / "M-Q4_K_M.gguf", table=table)
    assert gguf_layout([str(qwen4)])["host"] == table and gguf_layout([str(plain)])["host"] == 0
    assert llamacpp.pick_moe(qwen4, 32768, vram_gb=6) == llamacpp.pick_moe(plain, 32768, vram_gb=6) == 0
    assert llamacpp.pick_context(qwen4, 0, 6) == llamacpp.pick_context(plain, 0, 6)
    a, b = estimate_from_gguf(str(plain), 8192, "x -ngl 99"), estimate_from_gguf(str(qwen4), 8192, "x -ngl 99")
    assert abs(a["model_vram"] - b["model_vram"]) < 4096 and b["model_host"] == table and b["model_ram"] == 0
    gpu = {"vram_gb": 6, "gpus": [{"vram_gb": 6}]}
    assert "--n-cpu-moe" not in llamacpp.make_profile(cfg, "q4", qwen4, None, gpu, 8090)["server"]["command"]


def test_ngram_table_in_the_second_part(tmp_path):
    """Unsloth teilt Qwen 4 in zwei Dateien; die Tabelle steckt im zweiten Teil."""
    first = write_gguf(tmp_path / "M-UD-IQ4_XS-00001-of-00002.gguf")
    second = write_gguf(tmp_path / "M-UD-IQ4_XS-00002-of-00002.gguf", table=int(2 * GIB))
    est = estimate_from_gguf(str(first), 8192, "x -ngl 99")
    assert est["model_host"] == int(2 * GIB)
    assert est["model_vram"] == first.stat().st_size + second.stat().st_size - int(2 * GIB)


def _router(tmp_path, saved: dict | None = None):
    state = tmp_path / "state.json"
    if saved is not None:
        state.write_text(json.dumps(saved))
    cfg = LLMConfig(base_url="http://127.0.0.1:9", profiles={
        "moe": ProfileConfig(backend="openai", base_url="http://127.0.0.1:8099/v1", model="moe", num_ctx=8192,
                             server=ServerConfig(command="llama-server -m moe.gguf -ngl 99 -c 8192")),
        "extern": ProfileConfig(base_url="http://127.0.0.1:9/v1", model="qwen3")}, active="extern")
    return LLMRouter(cfg, state_path=state), state


def test_router_sets_and_remembers_moe(tmp_path):
    import asyncio
    router, state = _router(tmp_path)
    asyncio.run(router.set_moe("moe", 3))
    assert router.profiles["moe"].server.command.endswith(" --n-cpu-moe 3")
    assert json.loads(state.read_text())["moe"]["moe"] == 3 and not router.moe_auto("moe")
    asyncio.run(router.set_moe("moe", 2, auto=True))
    assert router.profiles["moe"].server.command.count("--n-cpu-moe") == 1 and router.moe_auto("moe")
    router.follow_moe("moe", 4)  # Automatik nach Kontext-Änderung
    assert " --n-cpu-moe 4" in router.profiles["moe"].server.command
    asyncio.run(router.set_moe("moe", 0))
    assert "--n-cpu-moe" not in router.profiles["moe"].server.command
    router.follow_moe("moe", 5)  # nicht mehr automatisch → bleibt aus
    assert "--n-cpu-moe" not in router.profiles["moe"].server.command
    with pytest.raises(Exception):
        asyncio.run(router.set_moe("extern", 2))  # Ollama: geht nicht
    # gemerkte Einstellung gilt nach einem Neustart
    again, _ = _router(tmp_path, {"moe": {"moe": {"auto": 2}}})
    assert " --n-cpu-moe 2" in again.profiles["moe"].server.command and again.moe_auto("moe")


def test_api_sets_moe_and_reports_it(tmp_path, cfg, monkeypatch):
    monkeypatch.setenv("ORBWISE_SKIP_WARMUP", "1")
    monkeypatch.delenv("ORBWISE_FAKE_LLM", raising=False)
    monkeypatch.setattr(mdl, "detect_gpu", lambda: {"vendor": "amd", "vram_gb": 4, "gpus": [{"vram_gb": 4}]})
    monkeypatch.setattr(router_mod, "_help_text", lambda command, env: "--n-cpu-moe N  keep experts of N layers on the CPU")
    gguf = write_gguf(tmp_path / "Big-MoE-Q6_K.gguf")
    cfg.llm.profiles = {
        "big": ProfileConfig(backend="openai", base_url="http://127.0.0.1:8099/v1", model="big", num_ctx=32768,
                             server=ServerConfig(command=f"llama-server -m {gguf} -ngl 99 -c 32768")),
        "extern": ProfileConfig(base_url="http://127.0.0.1:9/v1", model="qwen3")}
    cfg.llm.active = "extern"
    state = cfg.memory.dir.parent / "state.json"
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(json.dumps({"local_models": {"big": {"files": [str(gguf)], "downloaded": False}}}))
    from orbwise.server import create_app
    with TestClient(create_app(cfg), base_url="http://localhost:8765") as client:
        info = {p["name"]: p for p in client.get("/api/models").json()["profiles"]}["big"]["moe"]
        assert info["layers"] == LAYERS and info["experts"] == 8 and info["n"] == 0 and info["supported"]
        assert info["auto_n"] == 2 and not info["auto"]
        r = client.post("/api/models/big/moe", json={"mode": "auto"}).json()
        assert r == {"ok": True, "n": 2, "auto": True}
        info = {p["name"]: p for p in client.get("/api/models").json()["profiles"]}["big"]["moe"]
        assert info["n"] == 2 and info["auto"] and info["ram_gb"] == round(2 * 3 * EXPERT / 1e9, 1)
        assert client.post("/api/models/big/moe", json={"mode": "manual", "n": 3}).json()["n"] == 3
        assert client.post("/api/models/big/moe", json={"mode": "manual", "n": 9}).status_code == 400
        assert client.post("/api/models/big/moe", json={"mode": "off"}).json()["n"] == 0
        assert client.post("/api/models/extern/moe", json={"mode": "auto"}).status_code == 400  # kein MoE/llama.cpp
        # Kontext kleiner bei „automatisch“: weniger Experten müssen in den RAM
        client.post("/api/models/big/moe", json={"mode": "auto"})
        client.post("/api/models/big/context", json={"ctx": 8192, "mode": "tools"})
        saved = json.loads(state.read_text())["moe"]["big"]
        assert saved == {"auto": 2}  # 8k statt 32k spart hier nur Megabytes – zwei Schichten bleiben nötig


def test_auto_needs_a_known_gpu(tmp_path, cfg, monkeypatch):
    """Ohne erkannten Grafikspeicher wählt „Automatisch“ nicht blind alle Schichten – es lehnt mit Hinweis ab."""
    monkeypatch.setenv("ORBWISE_SKIP_WARMUP", "1")
    monkeypatch.delenv("ORBWISE_FAKE_LLM", raising=False)
    monkeypatch.setattr(mdl, "detect_gpu", lambda: {"vendor": "", "vram_gb": 0, "gpus": []})
    gguf = write_gguf(tmp_path / "Big-MoE-Q6_K.gguf")
    cfg.llm.profiles = {
        "big": ProfileConfig(backend="openai", base_url="http://127.0.0.1:8099/v1", model="big", num_ctx=32768,
                             server=ServerConfig(command=f"llama-server -m {gguf} -ngl 99 -c 32768")),
        "extern": ProfileConfig(base_url="http://127.0.0.1:9/v1", model="qwen3")}
    cfg.llm.active = "extern"
    from orbwise.server import create_app
    with TestClient(create_app(cfg), base_url="http://localhost:8765") as client:
        r = client.post("/api/models/big/moe", json={"mode": "auto"})
        assert r.status_code == 400 and "nicht erkannt" in r.json()["detail"]
        assert client.post("/api/models/big/moe", json={"mode": "manual", "n": 2}).json()["n"] == 2


def test_ngram_table_can_go_into_ram(tmp_path, monkeypatch):
    """Qwen 4: Tabelle von der Platte (Standard) oder fest im RAM (--load-mode none); wird gemerkt."""
    model = write_gguf(tmp_path / "Q4-Q4_K_M.gguf", table=int(2 * GIB))
    plain = write_gguf(tmp_path / "plain-Q4_K_M.gguf")
    monkeypatch.setattr(llamacpp, "server_help", lambda *a, **k: "-lm, --load-mode MODE\n--lazy-mode MODE")
    monkeypatch.setattr(router_mod, "_available_ram", lambda: 64 * GIB)
    state = tmp_path / "state.json"

    def make():
        cfg = LLMConfig(profiles={
            "q4": ProfileConfig(backend="openai", base_url="http://127.0.0.1:8099/v1", model="q4",
                                server=ServerConfig(command=f"llama-server -m {model} -ngl 99 -c 8192")),
            "plain": ProfileConfig(backend="openai", base_url="http://127.0.0.1:8098/v1", model="p",
                                   server=ServerConfig(command=f"llama-server -m {plain} -ngl 99"))}, active="plain")
        return LLMRouter(cfg, state_path=state)

    r = make()
    info = {p["name"]: p["table"] for p in r.describe()}
    assert info["plain"] is None and info["q4"]["mode"] == "disk" and info["q4"]["ok"] and info["q4"]["gb"] == 2.1
    run = __import__("asyncio").run
    run(r.set_table("q4", "ram"))
    assert r.profiles["q4"].server.command.endswith("-c 8192 --load-mode none")
    assert json.loads(state.read_text())["ngram_table"] == {"q4": "ram"}
    again = make()
    assert again.profiles["q4"].server.command.endswith("--load-mode none")
    run(again.set_table("q4", "disk"))
    assert again.profiles["q4"].server.command == f"llama-server -m {model} -ngl 99 -c 8192"
    # älterer Build ohne --load-mode: --no-mmap; zu wenig RAM: nicht möglich
    monkeypatch.setattr(llamacpp, "server_help", lambda *a, **k: "--no-mmap")
    run(again.set_table("q4", "ram"))
    assert again.profiles["q4"].server.command.endswith(" --no-mmap")
    run(again.set_table("q4", "disk"))
    monkeypatch.setattr(router_mod, "_available_ram", lambda: 3 * GIB)
    t = {p["name"]: p["table"] for p in again.describe()}["q4"]
    assert not t["ok"] and "Arbeitsspeicher" in t["why"]
    with pytest.raises(Exception, match="Arbeitsspeicher"):
        run(again.set_table("q4", "ram"))
    with pytest.raises(Exception, match="keine solche"):
        run(again.set_table("plain", "ram"))
