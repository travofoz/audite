# Audite Project Fix Plan

## Current Status
- ✅ Created `/Users/travis/dev/audite/` directory
- ✅ Copied structured code from `/Users/travis/listen/audite/`
- ✅ Set up uv environment with Python 3.12
- ✅ Installed all dependencies
- ✅ Created `.env` with HF token
- ✅ Updated AGENTS.md with uv commands
- ❌ Git initialization failed (wrong directory)

## Remaining Tasks

### 1. Fix Git Setup
```bash
cd /Users/travis/dev/audite
git init
git add .
git commit -m "Initial commit: Clean Audite project structure with uv environment"
```

### 2. Create GitHub Repository
```bash
gh repo create audite --public --description "Advanced Audio Transcription System" --clone=false
```

### 3. Set Up Remote and Push
```bash
git remote add origin git@github.com:travofoz/audite.git
git push -u origin master
```

### 4. Remove Picovoice References
```bash
# Already removed from .env and config.yaml
# Verify no unwanted references remain:
grep -r "picovoice\|hotword" . || echo "No unwanted references found"
```

### 5. Clean Up Original Directory
```bash
rm -rf /Users/travis/listen
```

### 5. Test Functionality
```bash
source .venv/bin/activate
python -m audite.cli.listen
# Test audio device selection and basic transcription
```

## Expected Final State
- Clean `/Users/travis/dev/audite/` with only new structured code
- Proper git repository on master branch
- GitHub repo at `https://github.com/travofoz/audite`
- Working uv environment
- All old cruft eliminated
- HF token properly configured (no 3rd party services)

## Notes
- Use `master` branch (NOT main)
- All commands should be run from `/Users/travis/dev/audite/`
- HF token: [configured in .env file]
- GitHub username: `travofoz`