# 四張犁國中學生榮譽榜

## Install (GitHub website, no command line)
1. Create a **public** GitHub repository named `student-honor-roll`.
2. Upload `index.html`, `scrape.py`, `requirements.txt`, `posts.json`, `README.md` into the repository root.
3. Create the workflow file at `.github/workflows/update.yml` using GitHub's **Add file > Create new file** and paste the contents from the ZIP. The leading dot in `.github` matters.
4. Go to **Settings > Pages > Build and deployment > Source > GitHub Actions**.
5. Go to **Actions > Update student honor roll > Run workflow**. Look for a green successful run.
6. Open `https://YOUR-USERNAME.github.io/student-honor-roll/`.
7. Add that URL as a link on the school website.

The workflow is scheduled daily at 01:23 UTC (09:23 Taiwan time), subject to GitHub scheduling delays. You can also run it manually. The website updates only after a successful run. The initial `posts.json` is empty until the first successful run.

## Important limitations
- This is an initial implementation, not yet validated by a live GitHub Actions run against the school website. The site's HTML structure or anti-bot behavior can require changes.
- The script searches selected keywords and up to five pages per keyword. It does **not** guarantee all historical announcements or every future achievement.
- Keyword and category heuristics can produce false positives or false negatives. Review results before prominently promoting the site.
- The script retrieves only public announcement pages, without credentials, and requests slowly. Confirm automated access is permitted by school policy.
- The workflow builds and publishes directly; it does not commit generated `posts.json` back to the repository. A later successful run replaces the deployed data.
- Do not publish private student information; link to approved public announcements only.
