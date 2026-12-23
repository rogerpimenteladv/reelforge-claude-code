---
allowed-tools: Bash(reelforge doctor:*), PowerShell(reelforge doctor:*)
description: Check that Python, FFmpeg and FFprobe are ready on this machine (Windows or Mac)
---

Run `reelforge doctor` and explain the result in plain language.
Compare the `reelforge` version it reports with this plugin's
version (6.4.68): if they differ, say so plainly — commands may call
flags the installed CLI does not have — and offer the installer
below to align them (never silently proceed on a skew).

Before running either installer below, disclose its full scope to
the user and only run it after the user approves that scope: the
installer may install Git, Python 3.12 and FFmpeg via winget
(Windows) or Homebrew (Mac), install the pinned pip package
`reelforge-claude-code[transcribe]==6.4.68` (falling back to the
core package with a warning if the extra cannot install; if the
pin is not on the pip index yet the installer fails closed and
installs nothing — it only falls back to the
latest unpinned release when the user explicitly sets
REELFORGE_ALLOW_LATEST=1),
and persist PATH changes (the Windows
user PATH in the registry — including normalizing its value type
and removing empty entries — or the Mac shell profile, including
rewriting/reordering the ReelForge/Homebrew PATH lines there).
Also disclose: if a venv or Conda environment is active, the
package installs into that environment instead of a permanent
user install; on Windows the winget no-scope retry may prompt
for administrator approval and winget source/package agreements
are auto-accepted; under the Windows `irm ... | iex` flow the
installer also prepends the scripts dir to the CURRENT PowerShell
session's PATH (that session only — already-open apps and other
terminals keep their old PATH until reopened, and in file mode
only new processes see the persisted user PATH); before the first
tool probe the Windows installer also runs `Refresh-Path`, which
rewrites the CURRENT PowerShell session's PATH by merging the
Machine and User entries and dropping relative/empty entries; it
saves the original session PATH first and restores it when it
finishes (success, return or throw), keeping only the promised
scripts-dir prepend, so the `Refresh-Path` rewrite itself does not
leak into the `irm ... | iex` session; on Mac with a
fish login shell, the persisted `fish_add_path --move` line sets
a fish UNIVERSAL variable (`fish_user_paths`, stored in
`~/.config/fish/fish_variables`) when it runs, so it applies to
every fish session, not just shells that read `config.fish`;
on Mac `brew install` may also upgrade outdated dependencies of
the packages it installs (Python/FFmpeg/Git), not only add the
named package; on Mac the installer also warns about (values
redacted) the Homebrew variables `HOMEBREW_PREFIX`, `HOMEBREW_CELLAR`, `HOMEBREW_REPOSITORY`,
`HOMEBREW_TEMP`, `HOMEBREW_CACHE`, `HOMEBREW_LOGS`,
`HOMEBREW_EDITOR`, `HOMEBREW_BROWSER`,
`HOMEBREW_FORCE_BREWED_GIT`, `HOMEBREW_FORCE_BREWED_CURL`,
`HOMEBREW_NO_AUTO_UPDATE`, `HOMEBREW_GIT_PATH`,
`HOMEBREW_CURL_PATH`, `HOMEBREW_CURLRC`, `CURL_HOME` (curl reads
`$CURL_HOME/.curlrc`), `FFREPORT` (`file=<path>` makes every
ffmpeg probe truncate that path), `RUBYOPT`/`RUBYLIB` (brew is
Ruby: they would inject code into it) and
`GIT_TRACE`/`GIT_TRACE_PACKET`/`GIT_TRACE_CURL` (they would write
trace files and leak headers from the git brew runs) and clears
them for the install only (they would choose the git/curl
binaries and curl config brew runs), and warns about but keeps `HOMEBREW_API_DOMAIN`,
`HOMEBREW_BOTTLE_DOMAIN`, `HOMEBREW_ARTIFACT_DOMAIN`,
`HOMEBREW_PIP_INDEX_URL`, `HOMEBREW_BREW_GIT_REMOTE` and
`HOMEBREW_CORE_GIT_REMOTE`, which can redirect brew downloads and
remotes to a mirror; on Mac the installer also warns about (values
redacted) and clears for the install only the `GIT_*` variables
`GIT_EXEC_PATH`, `GIT_SSH_COMMAND`, `GIT_SSH`, `GIT_ASKPASS`,
`GIT_CONFIG_COUNT`/`GIT_CONFIG_KEY_n`/`GIT_CONFIG_VALUE_n`,
`GIT_CONFIG_GLOBAL`, `GIT_CONFIG_SYSTEM`,
`GIT_CONFIG_PARAMETERS`, `GIT_PROXY_COMMAND`, `GIT_DIR`,
`GIT_WORK_TREE`, `GIT_TEMPLATE_DIR`, `GIT_SSL_CAINFO`, `GIT_TRACE2`/
`GIT_TRACE2_EVENT`/`GIT_TRACE2_PERF`/`GIT_TRACE2_CONFIG_PARAMS`,
`GIT_PAGER`/`PAGER`, `GIT_OBJECT_DIRECTORY`,
`GIT_ALTERNATE_OBJECT_DIRECTORIES`, `GIT_INDEX_FILE`,
`GIT_COMMON_DIR`, `GIT_CONFIG_NOSYSTEM`, `GIT_SSL_NO_VERIFY`
and `GIT_ALLOW_PROTOCOL` (Windows installers clear the same
`GIT_*` list) (they would redirect the git brew runs or inject
git config such as `core.sshCommand`), and the library-injection
variables `DYLD_INSERT_LIBRARIES`, `DYLD_LIBRARY_PATH`,
`DYLD_FALLBACK_LIBRARY_PATH`, `DYLD_FRAMEWORK_PATH`,
`DYLD_FALLBACK_FRAMEWORK_PATH` and `LD_PRELOAD`, and the pip variables `PIP_NO_INDEX` and `PIP_LOG` (warned about and cleared for the install only)
(honored by Homebrew binaries); the installers warn about (values redacted) and
clear/remove from their own Python/pip invocations, for the install
only, `PIP_NO_DEPS`, `PIP_REQUIRE_VIRTUALENV`, `PIP_USER`,
`PIP_TARGET`, `PIP_PREFIX`, `PIP_ROOT`, `PYTHONNOUSERSITE`,
`PYTHONHOME` and `PYTHONPATH` (restored in the Windows session
afterwards; the Mac shell is never changed), `PYTHONUSERBASE` (which would move
the user site away from the persisted PATH), the pip
constraint/binary variables `PIP_CONSTRAINT`,
`PIP_BUILD_CONSTRAINT`, `PIP_REQUIRE_HASHES`, `PIP_ONLY_BINARY`,
`PIP_NO_BINARY`, `PIP_PREFER_BINARY`, `PIP_NO_BUILD_ISOLATION`,
`PIP_EXISTS_ACTION`, `PIP_NO_COMPILE`, `PIP_NO_INDEX`, `PIP_LOG`,
`PIP_REQUIREMENT`, `PIP_EDITABLE`, `PIP_CONFIG_SETTINGS`,
`PIP_SRC`, and every other `PIP_<option>` form pip honors that
would change what/where/whether it installs or write files
(`PIP_REPORT`, `PIP_DRY_RUN`, `PIP_PRE`, `PIP_PYTHON`,
`PIP_PLATFORM`, `PIP_ABI`, `PIP_IMPLEMENTATION`,
`PIP_PYTHON_VERSION`, `PIP_IGNORE_REQUIRES_PYTHON`,
`PIP_FORCE_REINSTALL`, `PIP_IGNORE_INSTALLED`, `PIP_UPGRADE`,
`PIP_UPGRADE_STRATEGY`, `PIP_BREAK_SYSTEM_PACKAGES`,
`PIP_GLOBAL_OPTION`, `PIP_INSTALL_OPTION`, `PIP_KEYRING_PROVIDER`,
`PIP_VERBOSE`, `PIP_QUIET`, `PIP_TIMEOUT`, `PIP_RETRIES`,
`PIP_NO_CACHE_DIR`, `PIP_ROOT_USER_ACTION`, `PIP_USE_FEATURE`,
`PIP_USE_DEPRECATED`, `PIP_CHECK_BUILD_DEPENDENCIES`, `PIP_HASH`,
`PIP_NO_INPUT`, `PIP_ISOLATED`, `PIP_NO_CLEAN`, `PIP_COMPILE`,
`PIP_NO_WARN_CONFLICTS`, `PIP_NO_WARN_SCRIPT_LOCATION`,
`PIP_PROGRESS_BAR`, `PIP_DEBUG`, `PIP_USE_PEP517`,
`PIP_DISABLE_PIP_VERSION_CHECK`, `PIP_NO_COLOR`,
`PIP_NO_PYTHON_VERSION_WARNING`) — pip honors `PIP_<option>`
generically, so the denylist covers the full option surface
(those would add arbitrary requirements/editables or build
config, fake a successful no-op install, target another
platform/interpreter, or write a report to an arbitrary path), and the interpreter
variables `PYTHONINSPECT` (which would hang probes in a REPL),
`PYTHONVERBOSE`, `PYTHONPROFILEIMPORTTIME`, `PYTHONOPTIMIZE`,
`PYTHONDEBUG`, `PYTHONHASHSEED`, `PYTHONIOENCODING`,
`PYTHONUTF8`, `PYTHONMALLOC`, `PYTHONWARNINGS` (invalid values of
the first four kill every Python at startup; `PYTHONWARNINGS=error`
turns pip/dependency warnings into install errors), `PY_PYTHON`,
`PY_PYTHON3`, `PYTHONPYCACHEPREFIX`, `PYTHONDEVMODE`,
`PYTHONBREAKPOINT`, `PYTHONLEGACYWINDOWSFSENCODING`,
`PYTHONLEGACYWINDOWSSTDIO` and `PYTHONCOERCECLOCALE`, and the
build/temp variables `CC`, `CFLAGS`, `LDFLAGS`, `ARCHFLAGS`,
`CL`, `LINK`, `INCLUDE`, `LIB`, `TMPDIR`, `TEMP`, `TMP`,
`CXX`, `CPPFLAGS`, `AR`, `LD`, `RANLIB`, `STRIP`, `RUSTC`,
`RUSTC_WRAPPER`, `RUSTFLAGS`, `SDKROOT`, `DEVELOPER_DIR` and
`MACOSX_DEPLOYMENT_TARGET`
(they would steer any sdist build pip falls back to), set `PYTHONSAFEPATH=1` (the env form
of `python -P`, so a module in the current directory cannot
hijack probes/pip) for their own Python invocations, and warn
about but keep any custom pip index/proxy/CA (`PIP_INDEX_URL`, `PIP_EXTRA_INDEX_URL`, `PIP_FIND_LINKS`,
`PIP_TRUSTED_HOST`, `PIP_CONFIG_FILE`,
`PIP_PROXY`, `PIP_CERT`, `PIP_CLIENT_CERT`, `PIP_CACHE_DIR`,
and the proxy/CA variables pip and Homebrew's curl honor:
`HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY` (and lowercase forms),
`SSL_CERT_FILE`, `SSL_CERT_DIR`, `REQUESTS_CA_BUNDLE`,
`CURL_CA_BUNDLE` — warned about redacted, never cleared, since a
corporate proxy/CA may be the only route out); on Mac Homebrew (`brew`) is only needed if
usable Git (via brew or Apple's Command Line Tools), Python 3.11+
or FFmpeg is missing (the installer uses `brew` but does not install Homebrew
itself; with everything present it completes
without brew, and missing Git alone ends INCOMPLETE, exit 2);
and pip is bootstrapped with ensurepip (the Python-bundled pip,
not the latest) when absent, or upgraded unpinned when older
than 23. The permission
prompt is not a substitute for explaining this scope first.

- If `reelforge` itself is not found (CLI missing, not just FFmpeg):
  install it first — Windows: `powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -File
  '${CLAUDE_PLUGIN_ROOT}/install.ps1'` (the installer at the plugin
  root, never an editable install inside the plugin cache);
  Mac: `env -u BASH_ENV -u ENV -u PS4 -u SHELLOPTS sh '${CLAUDE_PLUGIN_ROOT}/install.sh'`
  (via `sh`, with `BASH_ENV`/`ENV` dropped so a startup file cannot
  run before the installer, and `PS4`/`SHELLOPTS` dropped so an
  inherited xtrace prompt cannot execute before the installer's
  own `set +x`; so it does
  not depend on the exec bit). Quote the substituted plugin-root
  path in SINGLE quotes (same rule as `python_executable` below:
  double quotes would expand `$`/backticks in the path; escape an
  embedded single quote as `''` in PowerShell, `'\''` in POSIX
  sh, `\'` in fish). The pip package alone does not install
  this plugin's commands/skills/agents. These installers are
  deliberately not pre-approved in `allowed-tools`: the permission
  prompt is the user's consent — never work around it.
- If FFmpeg or FFprobe is missing, same installers above (winget/brew).
- Either way, reopen Claude Code Desktop / Codex Desktop afterwards so
  it inherits the updated PATH.
- Invocation: plugin commands are namespaced —
  `/reelforge-claude-code:doctor`, `/reelforge-claude-code:edit-video`,
  `/reelforge-claude-code:onboard`. Plain `/doctor` is Claude Code's
  built-in diagnostic, NOT ReelForge. (Opening a clone of this repo
  also exposes short forms, except where a built-in shadows them.)
- Transcription needs the optional extra, pinned to this plugin's
  version and installed only with the user's explicit consent.
  Install it with the SAME interpreter `reelforge doctor` reports
  as `python_executable` — never assume `py -3.12`/`python3.12` is
  that interpreter (a supported 3.11, .venv or framework install
  would silently get the extra in the wrong environment):
  `'<python_executable>' -P -m pip install 'reelforge-claude-code[transcribe]==6.4.68'`
  (single-quote the interpreter path exactly like that: a `$` or
  backtick in the path expands inside double quotes in both
  PowerShell and POSIX shells, and an apostrophe in the path is
  escaped as `''` in PowerShell / `'\''` in POSIX shells /
  `\'` in fish; `-P` is safe-path, so a module in the current
  directory cannot hijack pip; afterwards re-run
  `reelforge doctor` and confirm the reported version still
  matches this plugin's 6.4.68 — if it differs, warn about the
  CLI/plugin skew instead of proceeding silently),
  adding `--user` on Windows only for a non-venv user install and
  `--break-system-packages` on Mac only for Homebrew Python
  (PEP 668); never bare `pip`/`py -3`/`python3` (Store stub or a
  too-new Python on Windows, 3.9 on Mac). If doctor does not report
  `python_executable` (older CLI) or that interpreter is not
  3.11-3.12, do NOT improvise another Python — be honest about
  the installer: it installs Python 3.12 only when NO usable
  Python >= 3.11 exists; on a machine with only a non-Store
  3.13/3.14 (python.org/winget on Windows, Homebrew/framework
  on Mac) it will use that Python and [transcribe] falls back
  to core-only INCOMPLETE, and rerunning it repeats that. The
  fix there is installing Python 3.12 manually (with the user's
  consent), then rerunning the installer so it can select 3.12.
  Windows exception: if the only Python >= 3.11 is the Microsoft
  Store build, the installer skips it (its redirected user site
  is not a permanent install) and brings Python 3.12 via winget
  instead, so rerunning the installer there does resolve it —
  no manual 3.12 install needed. The
  installers above already include it, falling back to the core
  package with a clear warning if the extra cannot install.
- The QA hook needs a POSIX shell on Windows (Git Bash, bundled with
  Git for Windows); without it the hook may error — install Git or
  ignore/disable the hook, renders are unaffected. Its matcher is
  `Bash|PowerShell|mcp__.*reelforge.*` (CLI and MCP renders): on hosts
  that expose only the Bash tool the
  PowerShell alternative simply never fires.
- The MCP server (`.mcp.json` / `.codex/config.toml`) calls plain
  `reelforge` from the app's PATH. In a project folder you did not
  create, a planted `reelforge.exe`/`reelforge.bat` (Windows) or
  `reelforge` script on a relative PATH entry could be resolved
  instead of the installed one and run when the project opens:
  in untrusted folders, disable the plugin/project MCP server and
  keep only the absolute-path registration below. A GUI/launchd-launched app may not
  inherit your shell PATH (login-shell profile on Mac): if it does not
  start, register the absolute path the installer printed, e.g.
  `codex mcp add reelforge -- /absolute/path/reelforge mcp` (Codex) or
  `claude mcp add --scope user reelforge -- /absolute/path/reelforge mcp`
  (Claude Code; `--scope user` = global, but inside a repo clone the
  project `.mcp.json` (plain `reelforge`) still shadows this global
  absolute-path registration — open your own project, or fix PATH so
  plain `reelforge` resolves). Inherited `PYTHONPATH`/`PYTHONHOME` from the app environment
can still inject modules into that MCP server process (only
`PYTHONSAFEPATH=1` is pinned). Note the plugin also ships its own
  `.mcp.json` server (plain `reelforge`): dedup is by command, not
  name, so the plugin server and this absolute-path registration can
  BOTH connect (9 tools twice; the plugin one may fail in a GUI app
  without PATH). If you see duplicates in `/mcp`, disable the plugin
  server there and keep the absolute-path registration.

Scope note: this command's `allowed-tools` pre-approves only
`reelforge doctor` (Bash/PowerShell). It does not pre-approve the
installers, pip, or any other command named above — those still
prompt for the user's consent, and that prompt is not a
substitute for disclosing the scope first. The same applies to
the skills: their `allowed-tools` lists pre-approve only the
exact read-only `reelforge` subcommands and
`input/**`/`work/**`/`output/**` reads listed there. The mutating
subcommands (`render`, `broll`, `3d`, `approval`, `transcribe`,
`extract-audio`, `preview`) are deliberately NOT pre-approved in
any command or skill — each run prompts, and that prompt is the
user's consent gate for writing/rendering. Anything else prompts
too.

Do not install anything without my approval.

Scope note: `allowed-tools` pre-approves only the exact `reelforge`
subcommands listed above — subcomandos exatos pré-aprovados;
argumentos/caminhos NÃO restringidos pelo curinga: the `:*`
wildcard does not restrict arguments or paths, so any arguments
or paths after a listed subcommand are pre-approved too and must
be reviewed before running. `Read`/`Edit` globs above cover any
file under the listed trees. Anything not listed still prompts
for the user's consent.
