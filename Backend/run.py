"""
Convenience script to start the development server.
Usage:  python run.py
"""

import uvicorn
from app.config import HOST, PORT, DEBUG

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=HOST,
        port=PORT,
        reload=DEBUG,       # auto-reload on code changes during development
    )
