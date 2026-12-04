"""Text-to-speech backends. Both are optional dependencies.

- gtts:    Google Translate TTS, good Indonesian voice, needs internet, writes MP3.
- pyttsx3: offline (Windows SAPI / espeak). Needs an Indonesian voice installed,
           otherwise it reads Indonesian with an English voice.
"""
from __future__ import annotations

import sys
from typing import Optional


def _pick_voice(engine, lang: str):
    for v in engine.getProperty("voices"):
        tags = " ".join([v.id, v.name or ""] + [str(x) for x in (v.languages or [])]).lower()
        if lang in tags or "indonesia" in tags:
            return v
    return None


def synthesize(text: str, out_path: Optional[str] = None, engine: str = "auto",
               lang: str = "id") -> Optional[str]:
    """Speak or save `text`. Returns the written file path, or None if spoken live."""
    if engine == "none":
        return None
    engines = ["gtts", "pyttsx3"] if engine == "auto" else [engine]
    problems = []
    for name in engines:
        try:
            if name == "gtts":
                from gtts import gTTS
                path = out_path or "speech.mp3"
                gTTS(text=text, lang=lang).save(path)
                return path
            if name == "pyttsx3":
                import pyttsx3
                eng = pyttsx3.init()
                voice = _pick_voice(eng, lang)
                if voice is not None:
                    eng.setProperty("voice", voice.id)
                else:
                    print("warning: no Indonesian voice installed; pronunciation will be wrong",
                          file=sys.stderr)
                if out_path:
                    eng.save_to_file(text, out_path)
                    eng.runAndWait()
                    return out_path
                eng.say(text)
                eng.runAndWait()
                return None
            problems.append(f"unknown engine {name!r}")
        except ImportError:
            problems.append(f"{name} not installed")
        except Exception as exc:  # network failure for gtts, driver failure for pyttsx3
            problems.append(f"{name} failed: {exc}")
    raise RuntimeError("no TTS engine worked: " + "; ".join(problems)
                       + ". Install with: pip install gTTS pyttsx3")
