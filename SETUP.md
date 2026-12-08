# HoopDeck Scheduler: setup guide

You do this once. It takes about 45 minutes. Do the steps in order.

When you're done you'll have a page at **https://lygsie.github.io/hoopdeck-scheduler/** where you upload a video or photo, write the caption, pick Instagram and/or TikTok and a time. GitHub checks every 15 minutes and posts anything that's due.

- **Instagram** posts go up automatically (Reels, photos and carousels).
- **TikTok** videos land in your TikTok inbox at the scheduled time. Open TikTok, paste the caption, tap Post. TikTok doesn't let unapproved apps post publicly, so this is the one manual step.

---

## Step 1. Make the repo public and turn on the page (3 min)

Why public: GitHub only hosts the page for free on public repos, and public repos get unlimited free automation minutes (private ones would run out with a check every 15 minutes). Your passwords and tokens are never visible: they're stored as encrypted GitHub secrets. Captions of scheduled posts will be visible to anyone who finds the repo, the same as the videos already in hoopdeck-media.

1. Open https://github.com/Lygsie/hoopdeck-scheduler/settings
2. Scroll to the bottom (**Danger Zone**), click **Change visibility**, choose **Public** and confirm.
3. In the left menu click **Pages**.
4. Under **Build and deployment**, set **Source** to **Deploy from a branch**, Branch **main**, folder **/docs**, and click **Save**.
5. Wait 1 to 2 minutes. https://lygsie.github.io/hoopdeck-scheduler/ should now open and ask for a GitHub token.

## Step 2. Create your GitHub token (5 min)

This lets the page save posts and upload media for you.

1. Open https://github.com/settings/personal-access-tokens/new
2. **Token name:** `hoopdeck scheduler`
3. **Expiration:** pick the longest option (or "No expiration" if offered). Put a reminder in your calendar a week before it expires.
4. **Repository access:** choose **Only select repositories** and pick **hoopdeck-scheduler** and **hoopdeck-media**.
5. **Permissions**, click **Add permissions** and set these to **Read and write**:
   - **Contents**
   - **Actions**
   - **Secrets**
   (Metadata: Read-only gets added automatically.)
6. Click **Generate token** and copy it (starts with `github_pat_`).
7. Open https://lygsie.github.io/hoopdeck-scheduler/, paste the token, click **Sign in**.
8. Go to the **Settings** tab and click **Save my token for the scheduler**. (This lets the scheduler renew your Instagram and TikTok logins on its own.)

## Step 3. Connect Instagram (15 min)

**3a. Make the HoopDeck Instagram a professional account** (skip if it already is)

1. In the Instagram app on the HoopDeck account: profile, ☰ menu, **Settings and activity**.
2. **Account type and tools**, **Switch to professional account**. Pick **Creator** or **Business**. Either works.

**3b. Create the Meta developer app** (easiest on a computer)

1. Open https://developers.facebook.com/apps and log in with your **personal** Facebook. Register as a developer if asked (free).
2. Click **Create app**. App name: `HoopDeck Scheduler`. Contact email: yours.
3. Use case: **Manage messaging and content on Instagram**. Click through and **Create app**.
4. Open the Instagram use case (**Use cases**, **Customize**), then **API setup with Unified login**. (Meta no longer offers "Instagram login" to new apps.)
5. If it asks for a **business portfolio**, create one (free). Name it `HoopDeck`. Then add the HoopDeck Instagram to it: business.facebook.com, **Settings**, **Accounts**, **Instagram accounts**, **Add**.
6. If it asks for a **configuration**, create one from the default template and make sure it includes `instagram_content_publish`.
7. Under **Generate access tokens**, click **Add account** and give HoopDeck the **Instagram Tester** role.
8. Accept the invite **on instagram.com in a browser** (the app doesn't show it): log in as HoopDeck, **Settings**, **Website permissions**, **Apps and websites**, **Tester invites**, **Accept**.
9. Back in the Meta dashboard, refresh, click **Generate token**, log in, choose the HoopDeck portfolio and Instagram account (skip the ad account), and copy the token straight away. Meta only shows it once. It starts with `EAA`.
10. In the scheduler: **Settings**, **Instagram**, paste it, **Save Instagram token**.

Leave the Meta app in Development mode and don't submit for review: it only posts to your own account. This kind of token doesn't expire.

## Step 4. Connect TikTok (15 min)

1. Open https://developers.tiktok.com and log in (your normal TikTok login is fine).
2. Click your profile icon, **Manage apps**, **Connect an app**. Choose yourself (individual) as the owner.
3. Fill in:
   - App icon: the HoopDeck logo (1024x1024)
   - App name: `HoopDeck Scheduler`
   - Category: whatever fits (e.g. Business or Productivity)
   - Description: `Private tool for HoopDeck to send its own videos to TikTok drafts.`
   - Terms of Service URL: `https://lygsie.github.io/hoopdeck-scheduler/terms.html`
   - Privacy Policy URL: `https://lygsie.github.io/hoopdeck-scheduler/privacy.html`
   - Platforms: **Web**, website URL `https://hoopdeck.app`
4. **Add products**: add **Login Kit** and **Content Posting API**.
   - In Login Kit, add the **Redirect URI**: `https://lygsie.github.io/hoopdeck-scheduler/` (exactly this, with the slash at the end. It's also shown in the scheduler's Settings tab.)
   - In Content Posting API, leave **Direct Post** off.
5. **Scopes**: make sure `user.info.basic` and `video.upload` are ticked.
6. At the top of the app page, flip the toggle from **Production** to **Sandbox**, click **Create Sandbox**, name it `main`, and choose to clone the production setup.
7. In the sandbox: **Sandbox settings**, **Target users**, **Add account**, and log in with the **HoopDeck** TikTok account. (It can take up to an hour to show.)
8. Still in the sandbox, find **Credentials** and copy the **Client key** and **Client secret**. Use the sandbox ones, not the production ones.
9. In the scheduler page: **Settings**, **TikTok**, paste both, **Save TikTok keys**.
10. Click **Connect TikTok**, log in as HoopDeck and approve. You'll come back to the scheduler page. Wait a minute, then click **Test connections**.

You don't need to submit the TikTok app for review. Sandbox is enough for sending drafts to your own account.

## Step 5. Phone alert for TikTok drafts (optional, 3 min)

TikTok doesn't accept a caption with drafts, so the scheduler can ping your phone with the caption to copy.

1. Install the free **ntfy** app (iPhone or Android).
2. In the scheduler **Settings**, copy the topic name under **Phone alert** and click **Save topic**.
3. In ntfy, tap **+**, enter that exact topic name, subscribe.

The **History** tab also has a **Copy caption** button for every TikTok post.

## Step 6. Test it

1. **Settings**, **Test connections**. After about a minute, Instagram and TikTok should both show green.
2. **New post**, pick a video, write a caption, tick both platforms, click **Post now**.
3. Check **History** after 3 to 5 minutes.

If something is red, the error message says why. Send a screenshot to Claude.

---

## How it works

- Posts are saved in `data/posts.json` in this repo.
- Media you upload goes to the public **hoopdeck-media** repo (`videos/` and `images/`), because Instagram needs a public link to fetch it. You can also pick anything already in hoopdeck-media.
- `.github/workflows/publish.yml` runs every 15 minutes and posts anything due. GitHub sometimes runs it 5 to 15 minutes late.
- `.github/workflows/weekly.yml` re-tests both connections every Monday (and renews older Instagram tokens).

## Limits worth knowing

- **TikTok:** at most 5 drafts waiting in your inbox per 24 hours. Open them in TikTok to clear them. Videos only (no photo posts).
- **Instagram:** 100 posts per 24 hours. Photos must be JPEG (the page converts them for you). Feed photos must be between 4:5 portrait and 1.91:1 landscape. Carousels: up to 10 items.
- A post more than 12 hours late (for example if GitHub was down) is marked **missed** instead of going out at a weird time. Use **Retry failed** to send it anyway.
- If a public repo has no activity for 60 days, GitHub pauses scheduled runs. The weekly check commits a small status update so this doesn't happen.
