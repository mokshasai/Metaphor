"""Hosted demo entrypoint; local execution continues to use run_web.py."""
import os

# Enforce the visitor boundary even when platform config omits runtime env values.
os.environ['CONSUMERSIM_PUBLIC_DEMO'] = '1'
os.environ.setdefault('CONSUMERSIM_DATA_DIR', '/tmp/consumersim')

from server import app

handler = app
