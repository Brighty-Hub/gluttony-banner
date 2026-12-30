# Gluttony live banner

Redraws `banner.png` about every 30 minutes from the Torn API.

## Setup
1. Create a **public** GitHub repository called `gluttony-banner`, with `main` as its branch.
2. In **Settings > Pages**, set **Source** to **GitHub Actions**.
3. In **Settings > Secrets and variables > Actions**, add a repository secret called `TORN_KEY`
   holding a new **Public access** Torn key. Never put the key in a file.
4. Upload the files from this folder: `banner.py`, `comp.txt`, `header.jpg`, `NewRocker.ttf`, `BarlowCondensed.ttf`, `OFL.txt`, `README.md`.
5. Choose **Add file > Create new file**, name it `.github/workflows/banner.yml`, paste in the
   contents of that file from this folder and commit. (Dragging hidden folders in can miss it.)
6. Watch the **Actions** tab. After a green tick the image is at
   `https://brighty-hub.github.io/gluttony-banner/banner.png`

## Put it on the faction page
`gluttony-description.txt` already includes the banner. To use it elsewhere, paste this in HTML view:

    <p><img src="https://brighty-hub.github.io/gluttony-banner/banner.png" alt="Gluttony live stats" style="max-width: 100%;" /></p>

Use the HTML view, not the image button, which may save a copy that never updates.

## Competition panel
Edit `comp.txt` on GitHub and commit. The banner redraws straight away. Blank title hides the panel.

## If it stops
GitHub pauses scheduled runs after 60 days without a commit. Editing `comp.txt` counts as one.
If a run fails, the last good banner stays up and the Actions tab shows why.

Fonts: New Rocker and Barlow Condensed, SIL Open Font License (`OFL.txt`).
