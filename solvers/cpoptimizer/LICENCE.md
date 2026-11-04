# CP Optimizer licence

For a person. The integration `cpoptimizer_python` runs without any licence: the cplex wheel
in its image carries the CP Optimizer Community Edition (`size-limited`). This file is for
the full edition, which the evaluator binds when a machine configures it.

## What you need

The full CP Optimizer, which comes with **IBM ILOG CPLEX Optimization Studio** (a licensed
install, not a single key file). The Community Edition is enough to run the integration, but
its size limits apply; the full edition removes them. Use a version with the same major
release as the image's Community Edition (22.2.0.0); a different major release is untested here.

## Get it

1. Academic use: IBM offers CPLEX Optimization Studio free to academics through the IBM
   Academic Initiative. You sign in with an IBMid and confirm academic eligibility. (Eligibility
   and the sign-up URL were not confirmed in research; check the Academic Initiative page.)
2. Commercial or trial use: the Optimization Studio trial or purchase from IBM.
3. The Community Edition needs no account: `pip install cplex==22.2.0.1` (already in the image).

## What you receive, and its form

An installed directory tree: `cpoptimizer/bin/x86-64_linux/cpoptimizer` under the install root
(for example `/opt/ibm/ILOG/CPLEX_Studio2211`). The integration binds that root read-only at
`/run/licence/cplex_studio` and sets `DCP_CPOPTIMIZER_EXEC` to the executable inside it.

## Store it

Keep the install where it is, or copy it to `~/.config/dcp-rosetta/licences/cpoptimizer/`
(never inside the repository). Keep it readable by your user only (`chmod 600` for files;
directories `700`).

## Configure

```sh
python -m evaluation.licences set cpoptimizer ~/.config/dcp-rosetta/licences/cpoptimizer/cplex_studio
```

The path is the install root, the directory that contains `cpoptimizer/`.

## Verify

```sh
python -m evaluation.licences check cpoptimizer
```

`check` solves the `cpoptimizer_python` pilot with the Studio executable. The result names
the edition `licensed`; `size-limited` means the Studio install was not bound. A path
without `cpoptimizer/bin/x86-64_linux/cpoptimizer` in it makes every run
`licence_unavailable` (`Executable file '/run/licence/cplex_studio/...' does not exists`).

## Terms

- The Community Edition is free under IBM's licence terms (`LI_en.txt` in the cplex wheel),
  with the size limits described in the integration's CONTRACT.md.
- Academic licences are for academic use. Read the terms that come with your licence before
  you publish benchmark results from the full edition; note any restriction in the report.
- The licence expires; a refusal then surfaces as `licence_unavailable` (see `errors` in
  `python/metadata.json`).
