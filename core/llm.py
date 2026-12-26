import logging
import os

import requests


def ask_llm(system, user, timeout=10):
    """Return the model's reply, or None if it is not configured or fails."""
    url, key, model = (os.environ.get(k) for k in ("LLM_URL", "LLM_API_KEY", "LLM_MODEL"))
    if not (url and key and model):
        logging.warning("LLM is not configured")
        return None
    try:
        r = requests.post(url, timeout=timeout, headers={"Authorization": f"Bearer {key}"}, json={
            "model": model,
            "temperature": 0,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        })
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"].strip()
    except Exception as e:
        logging.warning("LLM call failed: %s", e)
        return None