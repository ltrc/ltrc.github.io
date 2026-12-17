# Updating your information on the LTRC website

For student and alumni listings, use the [profile contribution page](https://ltrc.iiit.ac.in/people/contribute/)
to request a new profile, a correction, or a move from a student listing to
Alumni. The page links to the student and alumni profile form hosted on LTRC’s
OpnForm instance.

Use one form for both groups. Ask for the request type, full name, programme or
role, current student or alumni status, and an email for private follow-up.
For corrections and moves, ask for the existing listing and what should change
or be removed. Offer optional fields for graduation year, qualifications,
advisor or research area, lab affiliations, and a public email or webpage.

For direct edits, follow the instructions below.

Edit [`content/people.yaml`](content/people.yaml) and search for your name under
`members:`. Update the fields in your entry using the reference below. If you
are not listed yet, add an entry under the appropriate category comment.

This file supplies both the People pages and the member lists on lab pages, so
you only need to update your entry once. No code changes are needed.

## What you can change

Here is a fictional example showing every supported profile field. Replace the
example values with your own details and omit optional fields you do not need.

```yaml
  - name: "Asha Rao"
    type: phd
    role: "Research Scholar"
    qualification: "M.Tech in Computer Science"
    graduation_year: 2025
    area: "Machine Translation; Advisor: Your Advisor's Name"
    email: "your-address@students.iiit.ac.in"
    page: "https://example.com/"
    labs: ["MT-NLP Lab"]
```

| Field | What to enter |
| --- | --- |
| `name` | Your full display name. Required. |
| `type` | Your category: `faculty`, `staff`, `phd`, `ms`, `btech`, or `alumni`. Set this so your entry appears on the correct People page. |
| `role` | Your title or programme, such as `Assistant Professor`, `Research Scholar`, `MS by Research`, `Dual Degree (CLD)`, or `Alumni`. Required. |
| `qualification` | Your qualifications, if you want them displayed. Optional. |
| `graduation_year` | Your year of graduation as an unquoted four-digit integer, such as `2025`. Optional; omit it if unknown or you have not graduated. Shown on your profile and used by the Alumni year filter and sort controls. |
| `area` | Research interests and/or advisor information. Existing student entries commonly use `"Advisor: Full Name"`. Optional. |
| `email` | The email address you want displayed publicly. Optional. |
| `page` | A full URL to your personal or institutional webpage, including `https://`. Your name becomes a link to this page. Optional. |
| `labs` | A list of lab names from the table below. Optional; omit it or use `[]` if none apply. |

Only `name` and `role` are required by the schema, but you should always include
`type`: the People category pages filter entries using that field. Changing
`role` alone does not change your category.

Profiles currently have no photo field. Adding a photo or any other new kind of
profile information needs a separate code change; adding an unsupported YAML
field will not make it appear on the site.

### Lab memberships

Use the exact lab **name**, including capitalization, rather than the filename
or URL slug. Lab pages match these names exactly.

| Lab name for `labs` | Lab page |
| --- | --- |
| `MT-NLP Lab` | `/labs/mt-nlp` |
| `Speech Processing Lab` | `/labs/speech-processing` |
| `IREL` | `/labs/irel` |
| `Anusaaraka Lab` | `/labs/anusaaraka` |

For multiple affiliations, use a list such as:

```yaml
    labs: ["MT-NLP Lab", "Anusaaraka Lab"]
```

You do not need to add your profile to the lab's YAML file. Advisor text in
`area` does not automatically assign you to a lab; set `labs` separately.

## Adding yourself

First search the whole file for your name to avoid a duplicate. If you are
missing, add a new entry under the appropriate category comment within
`members:`, following the example above. A minimal entry looks like:

```yaml
  - name: "Your Full Name"
    type: ms
    role: "MS by Research"
```

Add any optional details you want to display. Do not create a second `members:`
section.

## Moving to alumni

Edit your existing entry to use `type: alumni` and update `role` to `"Alumni"`
or an appropriate description. Move the entire entry under the Alumni comment
to keep the file organized. Add `graduation_year` if known. Review your contact
details, webpage, and lab affiliations at the same time. Keeping a lab in `labs` keeps your entry on that
lab's member list, including after you change your type to `alumni`.

## YAML formatting tips

- Use spaces, not tabs. Match the example: two spaces before `- name:` and four
  before the other fields in that entry.
- Keep text values in quotes, especially text containing `:` or `#`.
- To leave out an optional field, remove its entire line. Do not leave a bare
  key such as `email:`; YAML treats that as a null value, which fails validation.
- Keep lab names inside a list, such as `["IREL"]`, rather than `labs: "IREL"`.
- Keep the existing `heading:`, `description:`, and `members:` structure intact.

## Submitting your changes

1. Fork [ltrc/ltrc.github.io](https://github.com/ltrc/ltrc.github.io) to your own
   account and create a branch for your update.
2. Edit `content/people.yaml` in your fork using the instructions above, then
   commit your changes with a message such as `Update Asha Rao's profile`.
3. Open a pull request from your branch to the `main` branch of
   `ltrc/ltrc.github.io`. Briefly describe what you changed.

If you already have write access, you can create a branch in the original
repository instead of forking it. Review the diff before opening your PR to
make sure it only includes the changes you intended.

Your update will appear on the website after the PR is merged and the
deployment succeeds.

## Other content updates

For changes beyond your profile, see the file map in the
[README](README.md#editing-content). Lab descriptions, projects, and publications
live in `content/labs/*.yaml`; news and events have their own content files.
Follow the structure of an existing entry when editing these files.

## Reviewing student and alumni submissions

On `ltrc-ops`, run `sudo ltrc-profiles list` to fetch completed responses from
OpnForm form 4. Replace 123 below with the submission ID.

```sh
sudo ltrc-profiles show 123
sudo ltrc-profiles approve 123
```

Use `sudo ltrc-profiles reject 123` to decline a request. Both decisions require
typed confirmation. Approval saves the exact patch shown for review. The
follow-up email and change instructions stay out of the patch.

For updates, blank fields preserve existing values. Read the change instructions
and supply explicit removals, for example `--remove page --remove email`.
Use `--target 'Exact Name'` or an existing profile URL to identify a listing.
Pass the same options to both `show` and `approve`. Resolve duplicate or
ambiguous entries manually. If a patch is stale, review it against current
main before applying any edits by hand.

After confirmation, approval sends the reviewed patch to the website server.
The publisher checks the current roster, builds the site in a temporary
checkout, commits only `content/people.yaml`, pushes main and runs the website
deployment script. A successful request appears as `published`.

If the roster changed, review the new diff and approve again. If publication
failed, run `sudo ltrc-profiles retry 123` to resume the approved request.
The publisher checks Git history before committing so it can retry a failed
deployment after a successful push. Use `sudo ltrc-profiles export 123` to
inspect the saved patch.

The review command runs `scripts/review_profiles.py` from
`/opt/opnform-poller/` on ltrc-ops. It uses Python 3, requests, PyYAML and
the API settings in `/etc/opnform-poller.env`. The decision history and patches
live in `/var/lib/opnform-poller/profile-reviews.db`. The SSH key under
`/etc/ltrc-profiles/` is restricted on the website server to running
`scripts/publish_profile.py` installed under `~/.local/lib/ltrc-profiles/`.
That directory also holds the repository deploy key and pinned GitHub host key.
