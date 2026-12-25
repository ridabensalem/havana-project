# Start here

This folder gives Claude Code everything it needs to build Havana Home Residence with Angular and Django, following the approved design.

## Set up

1. Install [Git](https://git-scm.com), [Docker Desktop](https://www.docker.com/products/docker-desktop/), [Node.js 24](https://nodejs.org) and [Claude Code](https://code.claude.com/docs).
2. Create an empty repository and clone it to your computer.
3. Copy everything from this folder into the repository, so that `CLAUDE.md` sits at the top level. Include the two hidden files, `.gitignore` and `.env.example`.
4. Commit it:

   ```
   git add .
   git commit -m "Add design, requirements and build guide"
   ```

5. Open a terminal in the repository and type `claude`.
6. Open `docs/PROMPTS.md` and paste the prompt from **step 0**.

## What is inside

| Path | What it is |
| --- | --- |
| `CLAUDE.md` | Rules that Claude Code reads automatically in every session |
| `docs/PROMPTS.md` | The prompts to paste, in order |
| `docs/ARCHITECTURE.md` | How the system is built |
| `docs/REQUIREMENTS-*.md` | What it must do, and why |
| `design/screens/` | The 11 approved screens. Open one in your browser to try it |
| `design/shots/` | Pictures of every screen and state |
| `design/DESIGN.md` | How to turn the screens into Angular |
| `design/check/` | A tool that compares the app with the design |

You can delete this file after the first commit.
