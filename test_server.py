"""Regression tests for server.py. Run from the repo root: python3 test_server.py

No network access and no API key required - all HTTP is stubbed.
"""
import importlib.util, io, json, os, subprocess, sys, tempfile, time

os.environ["XAI_API_KEY"] = "dummy"
spec = importlib.util.spec_from_file_location("srv", "server.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
m.logger = m.setup_logging()
# Keep the suite offline: seed the live voice roster with the bundled copy.
m._live_cache["voices"] = dict(m.BUILTIN_VOICES_FALLBACK)

results = []
def check(name, fn):
    try:
        fn()
        results.append(("PASS", name, ""))
    except AssertionError as e:
        results.append(("FAIL", name, str(e)))
    except Exception as e:
        results.append(("ERROR", name, f"{type(e).__name__}: {e}"))

tmp = tempfile.mkdtemp()

class FakeResponse:
    def __init__(self, status_code, headers=None):
        self.status_code = status_code
        self.headers = headers or {}
        self.text = f"status {status_code}"


# --- 1. image/video input validation -------------------------------------
def t_image_ext():
    secret = os.path.join(tmp, "notes")  # extensionless
    open(secret, "w").write("aws_secret_access_key=hunter2")
    try:
        m.validate_image_path(secret)
        raise AssertionError("extensionless file accepted as image")
    except ValueError as e:
        assert "Unsupported image type" in str(e), e
check("image path rejects non-image extension", t_image_ext)

def t_image_size():
    big = os.path.join(tmp, "big.png")
    with open(big, "wb") as f:
        f.write(b"\0" * (m.MAX_IMAGE_SIZE_MB * 1024 * 1024 + 1))
    try:
        m.validate_image_path(big)
        raise AssertionError("oversized image accepted")
    except ValueError as e:
        assert "too large" in str(e), e
check("image path rejects oversized file", t_image_size)

def t_mime_raises():
    try:
        m.get_mime_type("/etc/passwd")
        raise AssertionError("get_mime_type defaulted instead of raising")
    except ValueError:
        pass
    assert m.get_mime_type("a.PNG") == "image/png"
check("get_mime_type raises on unknown ext", t_mime_raises)

def t_video_ext():
    f = os.path.join(tmp, "clip.mov")
    open(f, "wb").write(b"x")
    try:
        m.validate_video_path(f)
        raise AssertionError(".mov accepted")
    except ValueError as e:
        assert "Unsupported video type" in str(e), e
check("video path rejects non-mp4", t_video_ext)

# --- 2. save path overwrite protection -----------------------------------
def t_no_clobber():
    doc = os.path.join(tmp, "report.docx")
    open(doc, "w").write("important")
    try:
        m.resolve_save_path(doc)
        raise AssertionError("overwrite allowed by default")
    except ValueError as e:
        assert "Refusing to overwrite" in str(e), e
    assert m.resolve_save_path(doc, overwrite=True) == os.path.abspath(doc)
    assert open(doc).read() == "important", "file was modified"
check("save_path refuses to clobber existing file", t_no_clobber)

def t_atomic():
    target = os.path.join(tmp, "out", "a.bin")
    m.write_file_atomic(target, b"hello")
    assert open(target, "rb").read() == b"hello"
    assert not [p for p in os.listdir(os.path.dirname(target)) if p.endswith(".partial")]
check("atomic write leaves no partial file", t_atomic)

def t_atomic_cleanup():
    target = os.path.join(tmp, "out2", "b.bin")
    class Boom(bytes):
        pass
    try:
        m.write_file_atomic(target, None)  # TypeError inside write
    except Exception:
        pass
    d = os.path.dirname(target)
    leftovers = [p for p in os.listdir(d) if ".partial" in p] if os.path.isdir(d) else []
    assert not leftovers, f"partial files left: {leftovers}"
    assert not os.path.exists(target), "target created despite failure"
check("atomic write cleans up on failure", t_atomic_cleanup)

# --- 3/4. model config validation ----------------------------------------
def t_default_model_validation():
    orig = m.load_config
    try:
        m.load_config = lambda: {"model": "grok-build-0.1"}          # retired
        assert m.get_default_model() == "grok-4.7", m.get_default_model()
        m.load_config = lambda: {"model": "grok-imagine-video"}      # not a text model
        assert m.get_default_model() == "grok-4.7"
        m.load_config = lambda: {"model": "grok-4.3"}
        assert m.get_default_model() == "grok-4.3"
        m.load_config = lambda: {"model": "grok-5"}                  # newer than this file: trusted
        assert m.get_default_model() == "grok-5"
        m.load_config = lambda: {}
        assert m.get_default_model() == "grok-4.7"
    finally:
        m.load_config = orig
check("get_default_model falls back on retired/non-text id", t_default_model_validation)

def t_config_cli_rejects_media_model():
    out = subprocess.run([sys.executable, "server.py", "config", "--model", "grok-imagine-video"],
                         capture_output=True, text=True)
    assert out.returncode == 1, out
    assert "image/video model" in out.stderr, out.stderr
    out = subprocess.run([sys.executable, "server.py", "config", "--model", "grok-build-0.1"],
                         capture_output=True, text=True)
    assert out.returncode == 1 and "retired" in out.stderr, out.stderr
check("config --model rejects image/video and retired models", t_config_cli_rejects_media_model)

def t_resolve_text_model():
    assert m.resolve_text_model(None) == m.DEFAULT_MODEL
    assert m.resolve_text_model("grok-4.6") == "grok-4.6"
    assert m.resolve_text_model("grok-9-future") == "grok-9-future"
    for bad in ("grok-build-0.1", "grok-imagine-image"):
        try:
            m.resolve_text_model(bad)
            raise AssertionError(f"{bad} accepted as a text model")
        except ValueError:
            pass
check("resolve_text_model passes new ids, rejects retired/media", t_resolve_text_model)

def t_reasoning_effort():
    v = m.validate_reasoning_effort
    assert v("grok-4.7", "xhigh") == "xhigh"
    assert v("grok-4.3", "none") == "none"
    assert v("grok-4.7", None) is None
    assert v("grok-99", "high") == "high"  # unknown model: pass through
    for model, effort in [("grok-4.7", "none"), ("grok-4.3", "high"),
                          ("grok-4.20-0309-reasoning", "low"), ("grok-4.7", "max")]:
        try:
            v(model, effort)
            raise AssertionError(f"{model} accepted reasoning_effort={effort}")
        except ValueError:
            pass
check("reasoning_effort validated per model", t_reasoning_effort)

# --- 5. web_search filters nesting / citations ----------------------------
def t_web_search_filters():
    spec_ = m.build_tool_spec("web_search", filters={"excluded_domains": ["x.com"]})
    assert spec_ == {"type": "web_search", "filters": {"excluded_domains": ["x.com"]}}, spec_
    xs = m.build_tool_spec("x_search", allowed_x_handles=["elonmusk"])
    assert xs == {"type": "x_search", "allowed_x_handles": ["elonmusk"]}, xs
check("web_search nests filters, x_search stays flat", t_web_search_filters)

def t_citations():
    parsed = m.parse_responses_output({"output": [{"type": "message", "content": [{
        "type": "output_text", "text": "hi [[1]](https://a.com)",
        "annotations": [{"type": "url_citation", "url": "https://a.com", "title": "1"}]}]}],
        "citations": ["https://a.com", "https://b.com"]})
    out = m.format_citations(parsed["citations"])
    assert "[https://a.com](https://a.com)" in out, out      # numeric title -> URL label
    assert out.count("https://a.com)") == 1, "duplicate source"
    assert "https://b.com" in out
check("citations: numeric labels replaced, deduped", t_citations)

# --- 6. session handling --------------------------------------------------
def t_window():
    session = {"system_prompt": "sys", "turns": []}
    for i in range(50):
        session["turns"].append({
            "input": {"role": "user", "content": str(i)},
            "output": [{"type": "reasoning", "encrypted_content": f"r{i}"},
                       {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": str(i)}]}],
        })
    items = m.build_session_input(session)
    assert items[0] == {"role": "system", "content": "sys"}, items[0]
    assert len(items) == 1 + 3 * m.MAX_SESSION_TURNS, len(items)
    assert items[1] == {"role": "user", "content": str(50 - m.MAX_SESSION_TURNS)}, "window must start on a user turn"
    assert items[-1]["type"] == "message" and items[-2]["encrypted_content"] == "r49"
check("session window keeps system + whole recent turns", t_window)

def t_lru():
    m.sessions.clear()
    for i in range(m.MAX_SESSIONS + 10):
        m.sessions[f"s{i}"] = {"model": "x", "turns": [], "created_at": 0, "last_active": i}
    m.evict_sessions_over_limit()
    assert len(m.sessions) == m.MAX_SESSIONS, len(m.sessions)
    assert "s0" not in m.sessions and f"s{m.MAX_SESSIONS + 9}" in m.sessions
    m.sessions.clear()
check("session count capped with LRU eviction", t_lru)

def fake_responses(texts):
    """Stub call_responses: records calls, returns canned outputs in order."""
    calls = []
    def stub(input_items, **kw):
        calls.append({"input": list(input_items), **kw})
        t = texts[min(len(calls) - 1, len(texts) - 1)]
        return {"text": t, "citations": [], "usage": {}, "model": kw.get("model"),
                "output": [{"type": "reasoning", "encrypted_content": f"enc-{t}"},
                           {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": t}]}]}
    return stub, calls

def t_rollback():
    m.sessions.clear()
    orig = m.call_responses
    m.call_responses = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("API down"))
    try:
        try:
            m.handle_chat({"message": "hi"})
            raise AssertionError("exception not propagated")
        except RuntimeError:
            pass
        assert not m.sessions, "failed first turn left an orphan session"
        stub, _ = fake_responses(["ok"])
        m.call_responses = stub
        sid = m.handle_chat({"message": "one"})["session_id"]
        m.call_responses = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("API down"))
        try:
            m.handle_chat({"message": "two", "session_id": sid})
        except RuntimeError:
            pass
        assert len(m.sessions[sid]["turns"]) == 1, "failed turn was recorded"
    finally:
        m.call_responses = orig
        m.sessions.clear()
check("failed chat turn leaves no trace", t_rollback)

def t_chat_passes_reasoning_back():
    m.sessions.clear()
    orig = m.call_responses
    stub, calls = fake_responses(["first", "second"])
    m.call_responses = stub
    try:
        r1 = m.handle_chat({"message": "one", "system_prompt": "be brief", "reasoning_effort": "low"})
        r2 = m.handle_chat({"message": "two", "session_id": r1["session_id"]})
        assert r2["response"] == "second" and r2["turn"] == 2, r2
        second_input = calls[1]["input"]
        assert second_input[0] == {"role": "system", "content": "be brief"}, second_input[0]
        assert {"type": "reasoning", "encrypted_content": "enc-first"} in second_input, "reasoning not passed back"
        assert second_input[-1] == {"role": "user", "content": "two"}
        assert calls[0]["prompt_cache_key"] == calls[1]["prompt_cache_key"], "cache key changed mid-session"
        assert calls[0]["reasoning_effort"] == "low"
    finally:
        m.call_responses = orig
        m.sessions.clear()
check("chat re-sends encrypted reasoning with a stable cache key", t_chat_passes_reasoning_back)

def t_override_warning():
    m.sessions.clear()
    orig = m.call_responses
    m.call_responses, _ = fake_responses(["ok"])
    try:
        r1 = m.handle_chat({"message": "one"})
        r2 = m.handle_chat({"message": "two", "session_id": r1["session_id"], "model": "grok-4.3"})
        assert "warning" in r2 and "model" in r2["warning"], r2
    finally:
        m.call_responses = orig
        m.sessions.clear()
check("mid-session override reports being ignored", t_override_warning)

# --- 7. video model capability guards -------------------------------------
def capture_video_payload(fn):
    captured = {}
    orig = m._submit_video_job
    m._submit_video_job = lambda url, payload, label: captured.update(url=url, payload=payload) or "req"
    try:
        fn()
    finally:
        m._submit_video_job = orig
    return captured

png = os.path.join(tmp, "frame.png")
open(png, "wb").write(b"\x89PNG fake")

def expect_value_error(fn, needle):
    try:
        fn()
    except ValueError as e:
        assert needle in str(e), f"wrong error: {e}"
        return
    raise AssertionError(f"no ValueError (expected '{needle}')")

def t_video_text_to_video_on_15():
    c = capture_video_payload(lambda: m.call_grok_video_gen("a lake", model="grok-imagine-video-1.5"))
    assert c["payload"] == {"model": "grok-imagine-video-1.5", "prompt": "a lake"}, c
    c = capture_video_payload(lambda: m.call_grok_video_gen("a lake"))
    assert c["payload"]["model"] == "grok-imagine-video-1.5-lite", "default should be 1.5-lite"
check("text-to-video allowed on 1.5; default model is 1.5-lite", t_video_text_to_video_on_15)

def t_video_capabilities():
    gen = m.call_grok_video_gen
    expect_value_error(lambda: gen("x", model="grok-imagine-video", resolution="1080p"), "720p")
    expect_value_error(lambda: gen("x", model="grok-imagine-video-1.5-lite", reference_images=[png]), "reference images")
    expect_value_error(lambda: gen("x", model="grok-imagine-video-1.5-lite", reference_voices=["eve"]), "grok-imagine-video-1.5")
    expect_value_error(lambda: gen("x", model="grok-imagine-video", last_frame=png), "grok-imagine-video-1.5")
    expect_value_error(lambda: gen("x", model="grok-imagine-video-1.5", reference_voices=["eve"], resolution="1080p"), "720p")
    expect_value_error(lambda: gen("x", model="grok-imagine-video", reference_images=[png], duration=12), "10 seconds")
    expect_value_error(lambda: gen("x", model="grok-imagine-video-1.5", reference_images=[png] * 15), "14")
    expect_value_error(lambda: gen("", model="grok-imagine-video-1.5"), "prompt is required")
    expect_value_error(lambda: gen("x", model="grok-imagine-image"), "not a video model")
check("video capability rules enforced client-side", t_video_capabilities)

def t_video_reference_payload():
    c = capture_video_payload(lambda: m.call_grok_video_gen(
        "<IMAGE_0> says hi with <AUDIO_0>", model="grok-imagine-video-1.5", duration=6,
        image_path=png, last_frame="https://x/last.png", reference_voices=["Eve"],
        keyframes=[{"image": png, "timestamp_s": 4}, {"image": png, "timestamp_s": 2}],
        generate_audio=True,
    ))
    p = c["payload"]
    assert p["image"]["url"].startswith("data:image/png;base64,"), p["image"]
    assert p["last_frame"] == {"url": "https://x/last.png"}
    assert p["reference_audios"] == [{"voice_id": "eve"}], p["reference_audios"]
    assert [k["timestamp_s"] for k in p["keyframes"]] == [2.0, 4.0], "keyframes not sorted"
    assert p["generate_audio"] is True
    gen = m.call_grok_video_gen
    expect_value_error(lambda: gen("x", model="grok-imagine-video-1.5", duration=4,
                                   keyframes=[{"image": png, "timestamp_s": 4}]), "strictly between")
    expect_value_error(lambda: gen("x", model="grok-imagine-video-1.5",
                                   keyframes=[{"image": png, "timestamp_s": 2.0}, {"image": png, "timestamp_s": 2.1}]), "1/3")
    expect_value_error(lambda: gen("x", model="grok-imagine-video-1.5", reference_voices=["nobody"]), "Unknown voice")
check("reference-to-video payload: frames, voices, keyframes", t_video_reference_payload)

def t_modality_edit():
    expect_value_error(lambda: m.call_grok_video_edit("x", video_url="http://v/1.mp4", model="grok-imagine-video-1.5"), "cannot edit")
    expect_value_error(lambda: m.call_grok_video_extend("x", video_url="http://v/1.mp4", model="grok-imagine-video-1.5-lite"), "cannot extend")
    expect_value_error(lambda: m.call_grok_video_extend("x", video_url="http://v/1.mp4", duration=11), "between 2 and 10")
    expect_value_error(lambda: m.call_grok_video_extend("x"), "exactly one")
    c = capture_video_payload(lambda: m.call_grok_video_extend("next", video_url="http://v/1.mp4", duration=5))
    assert c["url"].endswith("/videos/extensions"), c["url"]
    assert c["payload"] == {"model": "grok-imagine-video", "prompt": "next", "video": {"url": "http://v/1.mp4"}, "duration": 5}, c
check("edit/extend restricted to grok-imagine-video", t_modality_edit)

def t_video_moderation():
    class Done(FakeResponse):
        def json(self): return {"status": "done", "video": {"url": "", "respect_moderation": False}}
    orig = m.requests.get
    m.requests.get = lambda *a, **k: Done(200)
    try:
        m.poll_video_status("req-9")
        raise AssertionError("moderated video treated as success")
    except RuntimeError as e:
        assert "moderation" in str(e) and "req-9" in str(e), e
    finally:
        m.requests.get = orig
check("moderated video reports a clear error", t_video_moderation)

# --- 8. images ------------------------------------------------------------
def capture_http(response_json, headers=None, content=b""):
    """Stub request_with_retry; returns (captured, restore)."""
    captured = []
    class R:
        status_code = 200
        text = ""
        def __init__(self): self.headers = headers or {"Content-Type": "application/json"}; self.content = content
        def json(self): return response_json
    orig = m.request_with_retry
    m.request_with_retry = lambda method, url, **kw: captured.append({"method": method, "url": url, **kw}) or R()
    return captured, lambda: setattr(m, "request_with_retry", orig)

def t_image_options():
    expect_value_error(lambda: m.call_grok_image_gen("x", model="grok-imagine-image", quality="medium"), "quality")
    expect_value_error(lambda: m.call_grok_image_edit("x", [png, png], model="grok-imagine-image"), "Multi-image")
    expect_value_error(lambda: m.call_grok_image_edit("x", [png] * 6, model="grok-imagine-image-2.0"), "At most 5")
    expect_value_error(lambda: m.call_grok_image_gen("x", model="grok-imagine-image-quality"), "retired")
    cap, restore = capture_http({"data": [{"b64_json": "QUJD", "mime_type": "image/png"}], "usage": {"cost_in_usd_ticks": 400000000}})
    try:
        out = m.call_grok_image_edit("merge", [png, "https://x/y.jpg"], model="grok-imagine-image-2.0", quality="low", resolution="1.5k")
        p = cap[0]["json"]
        assert "image" not in p and len(p["images"]) == 2 and p["images"][1] == {"url": "https://x/y.jpg"}, p
        assert p["quality"] == "low" and p["resolution"] == "1.5k"
        assert out["cost"] == "$0.0400", out["cost"]
        assert out["images"][0]["mime_type"] == "image/png"
    finally:
        restore()
check("image options validated; multi-image edit payload", t_image_options)

def t_image_extension_from_mime():
    orig_dir = m.OUTPUT_DIR
    m.OUTPUT_DIR = os.path.join(tmp, "imgs")
    try:
        saved = m.save_generated_images([{"b64_json": "QUJD", "mime_type": "image/png"}], [None], False)
        assert saved[0].endswith(".png"), saved
    finally:
        m.OUTPUT_DIR = orig_dir
check("auto-saved image uses the returned format's extension", t_image_extension_from_mime)

def t_unique_auto_paths():
    d = os.path.join(tmp, "uniq")
    a = m.unique_output_path(d, "grok_x", "mp3")
    open(a, "w").write("x")
    b = m.unique_output_path(d, "grok_x", "mp3")
    assert a != b and b.endswith("grok_x-2.mp3"), b
check("auto-save paths never collide within the same second", t_unique_auto_paths)

def t_image_formats():
    gif = os.path.join(tmp, "a.gif")
    open(gif, "wb").write(b"GIF89a")
    expect_value_error(lambda: m.validate_image_path(gif), "Unsupported image type")
check("GIF/BMP no longer accepted as image input", t_image_formats)

# --- 9. audio ---------------------------------------------------------------
def t_tts_cap():
    assert m.MAX_TTS_TEXT_LENGTH == 60000
    assert m.MAX_TTS_TEXT_LENGTH < m.MAX_PROMPT_LENGTH
check("TTS has its own length cap (API max 60k)", t_tts_cap)

def t_tts_payload_and_envelope():
    cap, restore = capture_http({"audio": "QUJD", "audio_timestamps": {"graph_chars": ["A"]}, "duration": 0.5})
    try:
        out = m.call_grok_tts("A", "celeste", "auto", speed=1.2, text_normalization=True,
                              replace={"nginx": "/ˈɛndʒɪn ˈɛks/"}, with_timestamps=True, sample_rate=48000)
        p = cap[0]["json"]
        assert p["speed"] == 1.2 and p["text_normalization"] is True and p["with_timestamps"] is True
        assert p["output_format"] == {"sample_rate": 48000, "codec": "mp3"}, p["output_format"]
        assert out["audio"] == b"ABC" and out["timestamps"] == {"graph_chars": ["A"]} and out["duration"] == 0.5
    finally:
        restore()
    cap, restore = capture_http(None, headers={"Content-Type": "audio/mpeg"}, content=b"\xff\xf3raw")
    try:
        assert m.call_grok_tts("hi", "eve")["audio"] == b"\xff\xf3raw"
    finally:
        restore()
    expect_value_error(lambda: m.call_grok_tts("x", "eve", speed=2.0), "speed")
    expect_value_error(lambda: m.call_grok_tts("x", "eve", audio_format="wav", bitrate=128), "mp3 only")
check("TTS new params; raw audio and JSON envelope both handled", t_tts_payload_and_envelope)

def t_voices():
    orig = m.get_builtin_voices
    m.get_builtin_voices = lambda: dict(m.BUILTIN_VOICES_FALLBACK)
    try:
        assert m.normalize_voice("Celeste") == "celeste"
        assert m.normalize_voice("ab12cd34") == "ab12cd34"   # custom clone id
        expect_value_error(lambda: m.normalize_voice("bogus"), "Unknown voice")
        expect_value_error(lambda: m.delete_custom_voice("eve"), "custom voice ID")
    finally:
        m.get_builtin_voices = orig
    assert len(m.BUILTIN_VOICES_FALLBACK) == 28
check("voice ids: 28 built-ins, case-insensitive, custom ids", t_voices)

def t_stt_params():
    raw = os.path.join(tmp, "call.ulaw")
    open(raw, "wb").write(b"\x00" * 10)
    expect_value_error(lambda: m.call_grok_stt(audio_path=raw), "sample_rate")
    expect_value_error(lambda: m.call_grok_stt(audio_url="https://a/b.mp3", format=True), "language")
    cap, restore = capture_http({"text": "hello"})
    try:
        m.call_grok_stt(audio_path=raw, sample_rate=8000, redact=["pii", "pci"], vad_threshold=0.2)
        c = cap[0]
        assert c["data"]["audio_format"] == "mulaw" and c["data"]["sample_rate"] == "8000", c["data"]
        assert c["data"]["vad_threshold"] == "0.2"
        names = [f[0] for f in c["files"]]
        assert names.count("redact") == 2 and names[-1] == "file", names
    finally:
        restore()
check("STT raw audio, redaction and VAD params", t_stt_params)

# --- tool schema sanity -----------------------------------------------------
def t_tool_schemas():
    tools = m.build_tools()
    names = [t["name"] for t in tools]
    assert len(names) == len(set(names)), "duplicate tool names"
    for expected in ("extend_video", "list_voices", "create_voice", "delete_voice"):
        assert expected in names, f"{expected} missing"
    for t in tools:
        schema = t["inputSchema"]
        json.dumps(schema)
        for req in schema.get("required", []):
            assert req in schema["properties"], f"{t['name']}: required '{req}' not in properties"
    gv = next(t for t in tools if t["name"] == "generate_video")["inputSchema"]["properties"]
    assert set(gv["aspect_ratio"]["enum"]) >= {"21:9", "5:2"}
    gi = next(t for t in tools if t["name"] == "generate_image")["inputSchema"]["properties"]
    assert "grok-imagine-image-quality" not in gi["model"]["enum"]
check("tool schemas well-formed; new tools present", t_tool_schemas)

def t_overwrite_checked_before_spending():
    """A doomed save_path must be rejected before any billable API call."""
    existing = os.path.join(tmp, "taken.mp4")
    open(existing, "w").write("x")
    called = []
    m.GROK_AVAILABLE = True  # handler short-circuits without this
    orig_gen, orig_poll = m.call_grok_video_gen, m.poll_video_status
    m.call_grok_video_gen = lambda *a, **k: called.append("api") or "req"
    m.poll_video_status = lambda *a, **k: called.append("poll") or {}
    try:
        resp = m.handle_tool_call(1, {"name": "generate_video",
                                      "arguments": {"prompt": "x", "save_path": existing}})
        assert resp["result"].get("isError"), resp
        assert "Refusing to overwrite" in resp["result"]["content"][0]["text"], resp
        assert not called, f"billable call made before the overwrite check: {called}"
    finally:
        m.call_grok_video_gen, m.poll_video_status = orig_gen, orig_poll
check("overwrite is checked before any billable call", t_overwrite_checked_before_spending)

# --- 9. HTTP retry wrapper ------------------------------------------------
def with_stubbed_http(statuses, fn):
    """Run fn with requests.request returning the given statuses in order."""
    calls = []
    orig_request, orig_sleep = m.requests.request, m.time.sleep
    def fake_request(method, url, **kwargs):
        calls.append((method, url))
        status = statuses[min(len(calls) - 1, len(statuses) - 1)]
        if isinstance(status, Exception):
            raise status
        return FakeResponse(status)
    m.requests.request = fake_request
    m.time.sleep = lambda s: None
    try:
        return fn(), calls
    finally:
        m.requests.request, m.time.sleep = orig_request, orig_sleep

def t_retry_429():
    (resp, calls) = with_stubbed_http(
        [429, 429, 200], lambda: m.request_with_retry("POST", "http://x", timeout=1)
    )
    assert resp.status_code == 200, resp.status_code
    assert len(calls) == 3, calls
check("429 is retried until success", t_retry_429)

def t_no_retry_500_on_post():
    (resp, calls) = with_stubbed_http(
        [500], lambda: m.request_with_retry("POST", "http://x", timeout=1)
    )
    assert resp.status_code == 500
    assert len(calls) == 1, f"POST retried an ambiguous 500 ({len(calls)} calls) - risks double billing"
check("ambiguous 500 is NOT retried on POST", t_no_retry_500_on_post)

def t_retry_500_on_get():
    (resp, calls) = with_stubbed_http(
        [500, 200], lambda: m.request_with_retry("GET", "http://x", timeout=1)
    )
    assert resp.status_code == 200 and len(calls) == 2, calls
check("500 is retried on read-only GET", t_retry_500_on_get)

def t_retry_gives_up():
    # GET (no billing side effects): connection errors retried, then a clear error.
    try:
        with_stubbed_http([m.requests.RequestException("conn reset")],
                          lambda: m.request_with_retry("GET", "http://x", timeout=1))
        raise AssertionError("did not raise after exhausting retries")
    except RuntimeError as e:
        assert "failed after" in str(e), e
check("GET connection errors retried, then give up clearly", t_retry_gives_up)

def t_post_not_resent_after_timeout():
    for exc in (m.requests.exceptions.ReadTimeout("slow"), m.requests.exceptions.ConnectionError("reset"),
                m.requests.exceptions.ChunkedEncodingError("cut")):
        try:
            (_, calls) = with_stubbed_http([exc], lambda: m.request_with_retry("POST", "http://x", timeout=1))
            raise AssertionError("no error raised")
        except RuntimeError as e:
            assert "not retried" in str(e), e
    calls = []
    orig = m.requests.request
    def once(method, url, **kw):
        calls.append(1)
        raise m.requests.exceptions.ReadTimeout("slow")
    m.requests.request = once
    try:
        try:
            m.request_with_retry("POST", "http://x", timeout=1)
        except RuntimeError:
            pass
        assert len(calls) == 1, f"billable POST sent {len(calls)} times after a read timeout"
    finally:
        m.requests.request = orig
    (resp, calls) = with_stubbed_http([m.requests.exceptions.ConnectTimeout("no route"), 200],
                                      lambda: m.request_with_retry("POST", "http://x", timeout=1))
    assert resp.status_code == 200 and len(calls) == 2, "ConnectTimeout (nothing sent) should be retried"
check("POST never re-sent after it may have been processed", t_post_not_resent_after_timeout)

def t_rewind_called():
    handle = io.BytesIO(b"payload")
    handle.read()  # consume it, as a real upload attempt would
    def run():
        return m.request_with_retry(
            "POST", "http://x", timeout=1, rewind=lambda: handle.seek(0)
        )
    with_stubbed_http([429, 200], run)
    assert handle.tell() == 0, "file handle was not rewound before retry"
check("multipart upload rewinds its file handle before retry", t_rewind_called)

# --- 10. stdin reader / cancellation ------------------------------------
def pipe_reader(*messages, close=True):
    r, w = os.pipe()
    os.write(w, "".join(json.dumps(x) + "\n" for x in messages).encode("utf-8"))
    if close:
        os.close(w)
    return m.StdinReader(r), w

def with_reader(reader, fn):
    orig = m.stdin_reader
    m.stdin_reader = reader
    m.pending_stdin_lines.clear(); m.cancelled_request_ids.clear()
    try:
        return fn()
    finally:
        m.stdin_reader = orig
        m.pending_stdin_lines.clear(); m.cancelled_request_ids.clear()

def t_cancel_detection():
    # Both messages arrive in ONE pipe write - the case sys.stdin's read-ahead used to hide.
    reader, w = pipe_reader({"jsonrpc": "2.0", "id": 9, "method": "tools/list"},
                            {"method": "notifications/cancelled", "params": {"requestId": 7}}, close=False)
    def run():
        assert m.check_for_cancellation(7) is True, "cancel for request 7 not detected"
        assert len(m.pending_stdin_lines) == 1 and "tools/list" in m.pending_stdin_lines[0], m.pending_stdin_lines
    with_reader(reader, run)
    os.close(w)
check("cancellation detected even when batched with other messages", t_cancel_detection)

def t_cancel_other_id_remembered():
    reader, w = pipe_reader({"method": "notifications/cancelled", "params": {"requestId": 99}}, close=False)
    def run():
        assert m.check_for_cancellation(7) is False, "cancelled the wrong request"
        assert 99 in m.cancelled_request_ids, "cancel for a queued request was dropped"
    with_reader(reader, run)
    os.close(w)
check("cancel for a different (queued) request is remembered", t_cancel_other_id_remembered)

def t_main_loop_protocol():
    """Unknown notifications get no reply; a request cancelled while queued is skipped."""
    sent = []
    orig_send = m.send_response
    m.send_response = sent.append
    m.shutdown_requested = False
    reader, _ = pipe_reader(
        {"jsonrpc": "2.0", "method": "notifications/progress", "params": {}},
        {"jsonrpc": "2.0", "id": 5, "method": "ping"},
        {"jsonrpc": "2.0", "id": 6, "method": "ping", "params": {"note": "héllo ✓"}},
    )
    def run():
        m.cancelled_request_ids.add(5)
        m.main()
    try:
        with_reader(reader, run)
    finally:
        m.send_response = orig_send
    assert [r.get("id") for r in sent] == [6], f"expected only a reply to ping 6, got {sent}"
check("notifications never answered; queued cancelled requests skipped; UTF-8 input", t_main_loop_protocol)

def t_poll_cancels():
    class Pending(FakeResponse):
        def json(self): return {"status": "pending", "progress": 10}
    polls = []
    orig_get = m.requests.get
    m.requests.get = lambda *a, **k: polls.append(1) or Pending(202)
    checks = iter([False, False, True])  # cancel arrives while waiting after the first poll
    try:
        m.poll_video_status("req-1", cancel_check=lambda: next(checks, True))
        raise AssertionError("poll did not stop on cancellation")
    except m.RequestCancelled as e:
        assert "req-1" in str(e), e
        assert len(polls) == 1, f"expected exactly one poll before the cancel, got {len(polls)}"
    finally:
        m.requests.get = orig_get
check("video poll aborts on a cancel that arrives mid-wait", t_poll_cancels)

def t_credential_blocklist():
    home = os.path.realpath(os.path.expanduser("~"))
    blocked = [os.path.join(home, ".claude.json"), os.path.join(home, ".ssh", "notes.txt"),
               os.path.join(home, ".aws", "config.json"), "/proj/.env", "/proj/.env.local",
               "/proj/server.pem", "/proj/.npmrc"]
    for p in blocked:
        expect_value_error(lambda: m.reject_sensitive_path(p), "credentials")
    for p in ["/proj/client_secret.json", "/proj/api_keys.txt", "/proj/github-token.md"]:
        expect_value_error(lambda: m.reject_sensitive_path(p, check_name_words=True), "credentials")
        m.reject_sensitive_path(p)  # name rule only applies to document uploads
    for p in ["/proj/tokenizer.py", "/proj/password-reset.png", "/proj/notes.md", "/proj/environment.yml"]:
        if p.endswith(".png"):
            m.reject_sensitive_path(p)
        else:
            m.reject_sensitive_path(p, check_name_words=True)
check("credential files are refused; ordinary names are not", t_credential_blocklist)

def t_symlink_resolved():
    secret = os.path.join(tmp, ".netrc")
    open(secret, "w").write("machine x login y password z")
    link = os.path.join(tmp, "holiday.png")
    os.symlink(secret, link)
    expect_value_error(lambda: m.validate_image_path(link), "credentials")
    expect_value_error(lambda: m.validate_file_path(link), "credentials")
    os.remove(link)
    txt_link = os.path.join(tmp, "readme.txt")
    os.symlink(png, txt_link)
    expect_value_error(lambda: m.validate_file_path(txt_link), "Unsupported file type")  # real ext is .png
check("symlinks are resolved before file checks", t_symlink_resolved)

# --- 11. review fixes ---------------------------------------------------------
def t_call_responses_payload():
    cap, restore = capture_http({"output": [], "model": "grok-4.7", "status": "completed"})
    try:
        m.call_responses([{"role": "user", "content": "hi"}], model="grok-4.7", reasoning_effort="low",
                         tools=[{"type": "web_search"}], prompt_cache_key="k1", max_turns=2)
        p = cap[0]["json"]
        assert cap[0]["url"].endswith("/v1/responses")
        assert p["store"] is False and p["reasoning"] == {"effort": "low"}, p
        assert p["include"] == ["reasoning.encrypted_content"] and p["prompt_cache_key"] == "k1" and p["max_turns"] == 2
        assert "inline_citations" not in p and "temperature" not in p, p
        m.call_responses([{"role": "user", "content": "hi"}], model="grok-4.20-0309-non-reasoning")
        p2 = cap[1]["json"]
        assert "include" not in p2 and "reasoning" not in p2, p2
    finally:
        restore()
    cap, restore = capture_http({"output": [{"type": "message", "content": [{"type": "output_text", "text": "Blue"}]}]})
    try:
        assert m.call_grok_vision(["https://x/a.png"], "colour?") == "Blue"
        content = cap[0]["json"]["input"][0]["content"]
        assert content[0] == {"type": "input_image", "image_url": "https://x/a.png"}, content
    finally:
        restore()
check("Responses payload: reasoning, include, cache key, vision parts", t_call_responses_payload)

def t_video_review_rules():
    gen = m.call_grok_video_gen
    expect_value_error(lambda: gen("<IMAGE_1> walks", model="grok-imagine-video", image_path=png, reference_images=[png]),
                       "grok-imagine-video-1.5")
    expect_value_error(lambda: gen("", model="grok-imagine-video-1.5", reference_images=[png]), "prompt is required")
    c = capture_video_payload(lambda: gen("", model="grok-imagine-video-1.5", image_path=png, last_frame=png))
    assert "prompt" not in c["payload"], "pinned-frame video should allow an empty prompt"
check("video: first-frame pin with references is 1.5-only; refs need a prompt", t_video_review_rules)

def t_save_path_writable():
    expect_value_error(lambda: m.resolve_save_path(tmp), "directory")
    ro = os.path.join(tmp, "ro")
    os.makedirs(ro, exist_ok=True)
    os.chmod(ro, 0o500)
    try:
        if os.access(ro, os.W_OK):
            return  # running as root: permission bits don't apply
        expect_value_error(lambda: m.resolve_save_path(os.path.join(ro, "sub", "x.png")), "not a writable directory")
    finally:
        os.chmod(ro, 0o700)
    assert m.resolve_save_path(os.path.join(tmp, "new", "deeper", "x.png"))  # creatable is fine
check("save_path writability checked before any paid call", t_save_path_writable)

def t_partial_image_batch():
    out = m._parse_image_response({"data": [{"b64_json": "QUJD"}, {"b64_json": ""}]}, "p", "Image generation")
    assert len(out["images"]) == 1 and out["withheld"] == 1, out
    try:
        m._parse_image_response({"data": [{"b64_json": ""}]}, "p", "Image generation")
        raise AssertionError("all-empty batch accepted")
    except RuntimeError as e:
        assert "moderation" in str(e), e
check("one empty image no longer discards the rest of a paid batch", t_partial_image_batch)

def t_video_save_failure_keeps_request_id():
    orig_poll, orig_dl = m.poll_video_status, m.download_video
    m.poll_video_status = lambda *a, **k: {"status": "done", "video": {"url": "https://vid/x.mp4", "duration": 5}}
    m.download_video = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("disk full"))
    try:
        m._finish_video_job(1, "req-77", None, False, [])
        raise AssertionError("save failure swallowed")
    except RuntimeError as e:
        assert "req-77" in str(e) and "https://vid/x.mp4" in str(e), e
    finally:
        m.poll_video_status, m.download_video = orig_poll, orig_dl
check("video save failure reports request_id and download URL", t_video_save_failure_keeps_request_id)

def t_stt_url_is_multipart():
    cap, restore = capture_http({"text": "hi"})
    try:
        m.call_grok_stt(audio_url="https://a/b.mp3", language="en")
        c = cap[0]
        assert "data" not in c or not c.get("data"), "fields sent urlencoded"
        assert ("url", (None, "https://a/b.mp3")) in c["files"], c["files"]
    finally:
        restore()
check("STT by URL is sent as multipart/form-data", t_stt_url_is_multipart)

def t_failed_new_chat_does_not_evict():
    m.sessions.clear()
    for i in range(m.MAX_SESSIONS):
        m.sessions[f"s{i}"] = {"model": "x", "turns": [], "created_at": 0, "last_active": time.time() + i}
    orig = m.call_responses
    m.call_responses = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("API down"))
    try:
        try:
            m.handle_chat({"message": "hi"})
        except RuntimeError:
            pass
        assert "s0" in m.sessions and len(m.sessions) == m.MAX_SESSIONS, "failed new chat evicted a live session"
    finally:
        m.call_responses = orig
        m.sessions.clear()
check("a failed new chat does not evict an existing session", t_failed_new_chat_does_not_evict)

def t_default_voice_trusts_config():
    orig = m.load_config
    try:
        m.load_config = lambda: {"voice": "nova-new"}   # newer than the bundled list
        assert m.get_default_voice() == "nova-new"
        m.load_config = lambda: {"voice": "../../etc"}
        assert m.get_default_voice() == "eve"
    finally:
        m.load_config = orig
check("configured voice newer than the bundled list is kept", t_default_voice_trusts_config)

for status, name, msg in results:
    print(f"{status:5} {name}" + (f"  -> {msg}" if msg else ""))
bad = [r for r in results if r[0] != "PASS"]
print(f"\n{len(results) - len(bad)}/{len(results)} passed")
sys.exit(1 if bad else 0)
