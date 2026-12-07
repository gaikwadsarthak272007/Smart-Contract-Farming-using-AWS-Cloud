"""
One-command launcher for Smart Contract Farming Through AWS Cloud.
Run: python run.py
"""

import os
import uvicorn

if __name__ == "__main__":
    port = int(os.getenv("PORT") or os.getenv("APP_PORT", "8000"))
    print("=" * 64)
    print("  Smart Contract Farming Through AWS Cloud")
    print(f"  Server running at: http://127.0.0.1:{port}")
    print(f"  API Docs (Swagger): http://127.0.0.1:{port}/docs")
    print("=" * 64)
    uvicorn.run("backend.app:app", host="0.0.0.0", port=port, reload=False)
