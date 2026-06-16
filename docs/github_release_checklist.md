# GitHub Release Checklist

Use this checklist before creating or pushing the GitHub repository.

## Required

- Confirm that `.env` is not tracked.
- Confirm that no real `TUSHARE_TOKEN` exists in source code or Markdown.
- Confirm that raw data files are not tracked.
- Confirm that generated CSV/XLSX outputs are not tracked.
- Confirm that the original Word/PDF report is not tracked; publish the Markdown summary in `docs/research_report.md` instead.
- Run syntax checks: `python -m compileall src scripts tests`.
- Run tests: `pytest`.

## Recommended Commands

```powershell
cd new_energy_lithium_cta_enhancement
git init
git status
git add README.md .gitignore .env.example requirements.txt pyproject.toml docs src scripts tests data/.gitkeep outputs/.gitkeep
git commit -m "Initial lithium CTA research project"
gh repo create new-energy-lithium-cta-enhancement --public --source=. --remote=origin --push
```

## Public Repository Warning

If the repository will be public, review the entire Git history before pushing. If a secret was ever committed, remove it from history and rotate the credential.
