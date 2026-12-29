"""Run from the repo root: python -m pytest tests"""
import os
import sys
import tempfile

os.environ['DATABASE_URL'] = 'sqlite:///' + os.path.join(tempfile.mkdtemp(), 'test.db')
os.environ['FLASK_SECRET'] = 'test'
os.environ.pop('PUBLIC_URL', None)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'skitunes'))
