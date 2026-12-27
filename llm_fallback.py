"""🔁 AI fallback: Groq first, then Gemini, then OpenAI - automatically, if one fails (rate limit, outage, bad key, timeout).
Keys: GROQ_API_KEY (your normal one), GEMINI_API_KEY (free at aistudio.google.com), OPENAI_API_KEY. Models for the backups: GEMINI_MODEL / OPENAI_MODEL (optional).
wrap(client, settings) returns an object that works exactly like the normal client; if no backup key exists it behaves as before."""
import os
import types

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"


def _openai(key, base_url=None):
    from openai import OpenAI
    return OpenAI(api_key=key, base_url=base_url) if base_url else OpenAI(api_key=key)


def build_chain(primary, name="Groq"):
    chain = [(name, primary, None)]
    try:
        if os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"):
            chain.append(("Gemini", _openai(os.environ.get("GEMINI_API_KEY") or os.environ["GOOGLE_API_KEY"], GEMINI_URL), os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")))
        if os.environ.get("OPENAI_API_KEY"):
            chain.append(("OpenAI", _openai(os.environ["OPENAI_API_KEY"]), os.environ.get("OPENAI_MODEL", "gpt-4o-mini")))
    except Exception:
        pass
    return chain


class FallbackClient:
    def __init__(self, primary, chain=None, name="Groq"):
        self.primary = primary
        self.chain = chain or build_chain(primary, name)
        self.last_provider = self.chain[0][0]
        self.last_errors = []
        self.chat = types.SimpleNamespace(completions=types.SimpleNamespace(create=self._create))

    def __getattr__(self, k):                      # audio, models, ... come from the normal client
        return getattr(self.primary, k)

    def _create(self, **kw):
        self.last_errors = []
        for i, (name, client, model) in enumerate(self.chain):
            k = dict(kw)
            if model:
                k["model"] = model                 # each provider has its own model names
            try:
                c = client.with_options(timeout=30) if i < len(self.chain) - 1 and hasattr(client, "with_options") else client
                res = c.chat.completions.create(**k)
                if kw.get("stream"):               # an error on the very first chunk must also fall through to the next provider
                    it = iter(res)
                    first = next(it, None)
                    res = _chain_first(first, it)
                self.last_provider = name
                return res
            except Exception as e:
                self.last_errors.append(f"{name}: {str(e)[:90]}")
        raise RuntimeError("All AI providers failed - " + " | ".join(self.last_errors))


def _chain_first(first, rest):
    if first is not None:
        yield first
    yield from rest


def wrap(client, settings=None):
    """Use everywhere instead of the plain client."""
    if isinstance(client, FallbackClient):
        return client
    name = "Groq" if "groq" in str(getattr(client, "base_url", "groq")).lower() else "Primary AI"
    fc = FallbackClient(client, name=name)
    return fc if len(fc.chain) > 1 else client
