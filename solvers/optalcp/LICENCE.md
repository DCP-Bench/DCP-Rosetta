# OptalCP licence: what to acquire and how to configure it

For a person. The integration `optalcp_python` (`solvers/optalcp/python/`) cannot be
certified until this is done. Nothing here names a key, a path on any machine, or a
licence's content.

## What you need

The **Academic edition** (`optalcp-bin-academic`). It is free for academic research and
university teaching, and companies may use it to evaluate OptalCP. It has full functionality,
including solution values; that is what this benchmark checks.

Not enough: the **Preview edition** (`optalcp-bin-preview`, free, public). It reports objective
values only and every variable is absent from its solutions (probed 2026-11-04 with
`optalcp-bin-preview` 2026.4.0). Benchmark models cannot be checked with it.

For commercial or production use you need the **Full edition** (`optalcp-bin`), which is
licensed by OptalCP (see the Editions page below).

## Get it

1. Go to https://optalcp.com/docs/Quick%20Start/editions and use the "Academic license
   request" link there. It opens an e-mail to the OptalCP team. Give your GitHub username,
   your institution and a sentence on the use (for example: benchmarking scheduling models
   for the DCP-Bench / DCP-Rosetta project).
2. Wait for the team to grant access to the private repository
   `ScheduleOpt/optalcp-py-bin-academic`. The repository is private: a 404 from the GitHub
   API or the web page is the expected answer until access is granted.
3. Create a GitHub token or sign in to git as your granted user, then on the machine:
   `git config --global credential.helper store` (as the Editions page says).

The fastest route to a working setup is the academic edition; the full edition is the upgrade
path for commercial work.

## What you receive, and its form

A pip-installable Python package, `optalcp-bin-academic`, that contains the solver binaries
per platform (`optalcp_bin_academic/bin/<platform>/optalcp`) and the function
`get_solver_path()`. It is installed from git, not from PyPI.

## Store it

Install it into a private directory outside the repository, with no dependencies (the
`optalcp` API comes from the image):

```sh
pip install --no-deps --target ~/.config/dcp-rosetta/licences/optalcp \
    "git+https://github.com/ScheduleOpt/optalcp-py-bin-academic@<tag>"
chmod 700 ~/.config/dcp-rosetta/licences
chmod -R a+rX ~/.config/dcp-rosetta/licences/optalcp
```

The install itself must be readable by every user: the container runs as an unprivileged
user (65534), and the folder is bound into it as it is. The 0700 folder around it keeps the
other users of the machine out, since they cannot pass through it, while the container sees
only the bound folder and never the one around it.

Use the tag the OptalCP team gives you (for example `v2026.11.0`, the version the API
image pins), or `@latest` if they say so. The directory must hold the package itself, as
`--target` makes it. Never copy the binary or the directory into the repository or an image.

## Configure

```sh
python -m evaluation.licences set optalcp ~/.config/dcp-rosetta/licences/optalcp
```

This stores the path in `.dcp-licences.json` (paths only, outside the repository's history).

## Verify

```sh
python -m evaluation.licences check optalcp
```

It checks the directory, then solves a pilot model with the licence bound. Nothing about the
licence is printed.

If it fails, tell the agent the last line it printed. Two things it can show that need
attention: a network or licence-server error (the container has no network, so the edition
must run without one), and the solver's own licence refusal (the text of that refusal is what
goes under `errors` in `solvers/optalcp/python/metadata.json`).

## Terms

- The academic edition is for non-commercial research and teaching. Its agreement is in the
  package's `LICENSE.md`, which you can read once you have access. Check it before you publish
  benchmark results or redistribute anything derived from the binary.
- Do not put the academic binary into an image or into a repository: the evaluator mounts it
  read-only at run time, and results name only the edition.
- Full edition: commercial licence from OptalCP, required for commercial use.
