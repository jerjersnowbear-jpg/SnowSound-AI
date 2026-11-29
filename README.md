# SnowSound AI v0.1.0
Independent local music-creation prototype. No Suno API, account, or proprietary assets used.

## Run
1. Install and start ACE-Step 1.5 following its official instructions: https://github.com/ace-step/ACE-Step-1.5 . Start its REST API server (default port 8001) and download the desired weights per upstream documentation.
2. Install Python 3.10+ if needed. From this folder run `python server.py` (Windows: `py server.py`).
3. Open http://127.0.0.1:8765. Select a mode, enter a prompt, accept rights acknowledgement, and generate. If your local engine uses a different address, set `ACE_URL` before starting; optionally set `ACE_API_KEY` if the engine requires it.

API contract: https://github.com/ace-step/ACE-Step-1.5/blob/main/docs/en/API.md
Model card: https://huggingface.co/ACE-Step/acestep-v15-base

This is a local single-user prototype, not a production web service. Do not expose it directly to the internet. Jobs are in memory and lost on restart; audio is served from the upstream engine on demand. No persistent library, stems, authentication, quotas, music-quality validation, copyright clearance, or precise note editing. The model is external and is not bundled. Rights acknowledgement is informational, not an enforceable clearance system. Review each model/checkpoint and output rights separately. No real GPU generation has been verified in this environment. Test with `python -m unittest -v`.
