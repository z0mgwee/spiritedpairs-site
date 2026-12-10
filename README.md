# Spirited Pairs website

A small, fast site for the [Spirited Pairs YouTube channel](https://www.youtube.com/@SpiritedPairs),
hosted free on GitHub Pages. It checks YouTube every 30 minutes and adds new episodes by itself.
There's no database and no admin panel: one settings file, `config.json`, controls the content.

```
config.json                  <- the only file you normally edit
update.py                    <- fetches videos from YouTube, writes site/data.json
site/                        <- the web page (index.html, style.css, app.js, data.json)
data/videos.json             <- archive of every video seen
.github/workflows/site.yml   <- the 30-minute schedule that runs update.py and publishes
deploy/                      <- alternative: self-hosting on a Raspberry Pi
```

## How it updates itself

1. Every 30 minutes GitHub runs `update.py` (free for public repositories).
2. It reads the channel's public RSS feed, which lists the newest 15 videos. No key is needed.
3. New videos are added to `data/videos.json` and committed to the repo. Old ones are never
   dropped, so the archive keeps growing.
4. If anything changed, the site is republished. A new upload shows up within about 30 to 60 minutes.

Editing any file on github.com (for example `config.json`) republishes the site right away.

## One-time setup

### 1. Put the files on GitHub

1. Sign in at <https://github.com> and create a **new public repository**, e.g. `spiritedpairs-site`.
   Don't add a README or license (this folder already has one).
2. Push this folder to it:

   ```bash
   cd c:/Claude/SpiritedPairs
   git init -b main
   git add .
   git commit -m "Spirited Pairs website"
   git remote add origin https://github.com/YOUR-USERNAME/spiritedpairs-site.git
   git push -u origin main
   ```

### 2. Turn on Pages

In the repository: **Settings > Pages > Build and deployment > Source: GitHub Actions**.
Then **Actions** tab > **Update videos and publish site** > **Run workflow**.
After a minute or two the site is live at `https://YOUR-USERNAME.github.io/spiritedpairs-site/`.

### 3. Load the back catalog (optional, recommended)

The RSS feed only covers the latest 15 videos. To include all of them, add a free YouTube Data API key:

1. Go to <https://console.cloud.google.com/>, create a project, open **APIs & Services > Library**,
   and enable **YouTube Data API v3**.
2. **APIs & Services > Credentials > Create credentials > API key**. Restrict it to the YouTube Data API.
3. In the GitHub repository: **Settings > Secrets and variables > Actions > New repository secret**,
   name `YOUTUBE_API_KEY`, value = the key. Secrets are never shown in the public repo or logs.
4. Run the workflow again from the Actions tab.

With a key, every run does a full sync (a couple of units of the 10,000 free daily quota), so
deleted or privated videos also disappear from the site.

### 4. Point spiritedpairs.com at it

1. In the repository: **Settings > Pages > Custom domain**: enter `spiritedpairs.com` and save.
2. At GoDaddy, open **DNS** for spiritedpairs.com and set:

   | Type | Name | Value |
   |---|---|---|
   | A | @ | 185.199.108.153 |
   | A | @ | 185.199.109.153 |
   | A | @ | 185.199.110.153 |
   | A | @ | 185.199.111.153 |
   | CNAME | www | YOUR-USERNAME.github.io |

   Delete any other A record on `@` (GoDaddy's website builder adds one). Leave MX records alone
   if you use GoDaddy email.
3. Once GitHub shows the domain as verified (minutes to a few hours), tick **Enforce HTTPS**.
4. When the new site is showing, you can cancel the GoDaddy website builder plan. Keep the domain
   registration.

GitHub also recommends verifying the domain under your account's **Settings > Pages**, which stops
anyone else from claiming it.

## Managing content (config.json)

Edit `config.json` directly on github.com (pencil icon), commit, and the site republishes.

| Setting | What it does |
|---|---|
| `site.tagline`, `site.about` | Text on the page. |
| `site.contact_email` | Shows a "Get in touch" button when set. The site publishes it scrambled so spam bots can't read it. |
| `featured_video` | Video ID to show at the top. Leave `""` for the newest. |
| `hidden_videos` | List of video IDs to leave off the site, e.g. `["abc123XYZ_0"]`. |
| `hide_shorts` | `true` to leave Shorts off the site. |
| `categories` | Title keywords that tag a video, e.g. Interviews. Filter buttons appear once there are 2+ kinds. |
| `video_overrides` | Fix how a title displays. See below. |
| `social` | Links in the footer; empty ones are hidden. |

A video ID is the part after `v=` in a YouTube link: `youtube.com/watch?v=`**`VmTeKT4jvjw`**.

**Titles.** The site splits "Spirited Pairs - *Cigar* with *Whiskey*" into the cigar and the pour.
When a title has no "with" or "and" the whole title shows as one line. To fix that, add an override:

```json
"video_overrides": {
  "VmTeKT4jvjw": { "cigar": "Apostate Endowment Petite Corona", "spirit": "Stranahan's Colorado" }
}
```

Naming future uploads "Spirited Pairs - Cigar with Whiskey" avoids needing overrides.

**Look and feel:** colors and fonts are at the top of `site/style.css`.

## Good to know

- The repository is public: anyone can see the site's code and video list (all of it is public on
  YouTube anyway). The API key stays private in GitHub Secrets.
- GitHub's schedules can run a few minutes late at busy times.
- GitHub pauses scheduled workflows in repos with no commits for 60 days. The workflow makes a small
  keep-alive commit on the 1st of each month so that never happens. If it ever does pause, the
  Actions tab shows a button to re-enable it.

## Alternative: self-host on a Raspberry Pi

`deploy/` holds a Raspberry Pi setup (Caddy web server, 15-minute timer, Cloudflare Tunnel). Use
either GitHub Pages or the Pi, not both. On the Pi:

```bash
scp -r SpiritedPairs pi@raspberrypi.local:~/      # from your PC
cd ~/SpiritedPairs && chmod +x deploy/install-pi.sh && sudo ./deploy/install-pi.sh
```

The site is then at `http://<pi-address>:8080`. To put it online without opening router ports,
add spiritedpairs.com to a free Cloudflare account, create a tunnel under **Zero Trust > Networks >
Tunnels**, and route `spiritedpairs.com` to `http://localhost:8080`. The optional API key goes in
`/etc/spiritedpairs.env` as `YOUTUBE_API_KEY=...`.
