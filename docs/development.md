# Development

```
python3 build.py check        # shared scripts in sync?
python3 build.py sync         # regenerate copies after editing a shared script
python3 build.py zip          # Claude.ai release files: dist/claude-ai/ (plugin bundles,
                              # Coach Project template) and dist/skills/<skill>.zip
python3 -m unittest discover -s tools -p 'test_*.py'
for t in plugins/*/skills/*/tests; do python3 -m unittest discover -s "$t"; done
```

From a local clone, install with `/plugin marketplace add /path/to/claude-coach`.

Authoring rules are in [CLAUDE.md](../CLAUDE.md); design decisions and open
questions in [skill-map.md](skill-map.md).
