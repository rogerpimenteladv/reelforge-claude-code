# Changelog

## 6.4.68

- Dashboard v91 REBUILT from scratch (Roger rejected v89/v90 as too
  similar to the old one): full-screen cinematic black/gold hero,
  golden particle orb (canvas + static fallback, reduced-motion
  safe), giant editorial serif headline with gold italic, spaced
  mono, numbered chapters, compact text nav, chapter 00 step-by-step
  per AI, marquee + final CTA, scroll progress/reveal. All features
  preserved (builder/demos/galleries/benchmark/ecosystem/flow/FAQ/
  EN-PT). Visual audit via desktop+mobile screenshots. Guards
  tests/test_audit_6468_dashboard.py; 1757 tests.

- Audit loop, 9-front round over 6.4.66 (docs/plugin/render clean;
  render 1080x1920, -13.96 LUFS). Dashboard v90: chapter-00 title
  and copy buttons translated, copy feedback via copyTxt (no false
  "Copiado"), pin only on the Claude route (Codex unpinned per
  AGENTS.md; section 08 Claude card pinned), quick search includes
  chapter 00, ARIA tabs + arrow keys, onboard example labeled.
  Code: ecosystem git commands clear the full GIT_* surface the
  installers clear. Security: HF/proxy/CA env cleared before the
  faster_whisper import (hub reads env at import; XDG_CACHE_HOME
  and tokens included, fail-closed if already imported); hook
  reads $CLAUDE_PLUGIN_ROOT from the environment instead of textual
  substitution inside double quotes. Guards tests/test_audit_6467.py;
  1753 tests.

## 6.4.66

- Dashboard reconstruído (v89): hero cinematográfico preto/dourado
  com partículas (reduced-motion respeitado), capítulo 00 de cara
  com passo a passo por IA — Claude Code Desktop (plugin completo),
  Codex Desktop (AGENTS.md + MCP, honesto) e Terminal/CLI — comandos
  copiáveis exatos, números com evidência; todas as funcionalidades
  anteriores preservadas (builder, demos, galerias, benchmark,
  ecossistema/3 modos, fluxo, FAQ, EN/PT, acessibilidade, mobile).

## 6.4.65

- Audit loop, 9-front rounds over 6.4.64 (09:03 + 10:03 -03;
  docs clean, dashboard prompts regenerated, render pipeline
  clean at 1080x1920/-13.8 LUFS/QA 11/11; CI #114 red only from
  5 macOS jobs cancelled without a runner, release/PyPI still
  6.4.63). Code: audio_mix cue-path shadowing repaired (mix was
  broken), MCP oversized-line drain deadline enforced, QA ASS
  Format:/PlayResY parsing, FBX deep/long traversal scan, studio
  single-phrase hook kept, motion progress-ring span, square
  cover geometry, distinct-output checked before symlink refusal.
  Security: OpenCV tracking pinned to CAP_FFMPEG (no GStreamer
  pipeline injection via filename), ecosystem git config
  /dev/null + fsmonitor/pager off, transcribe HF cache/proxy/CA
  env cleared, voice POSIX mkdir/find option injection.
  Render: stereo forced in render+mix (mono no longer collapses
  stereo music), progress bar inside the safe zone, cinema
  template descriptions honest, silent-render warning.
  Plugin/installers: Machine PATH shadow skips UNC/relative,
  scripts dir drive-letter only, HOMEBREW_*/build/GIT_* denylist
  parity across installers, redaction newline+bidi+cap, PATHEXT
  from registry, profile non-regular refused, hook env denylist,
  PE header-only read, Render-Example push inside try.
  Guards tests/test_audit_6465*.py; 1741 tests.

## 6.4.64

- Audit loop, 9-front round over 6.4.63 (dashboard, publication,
  CI and real render clean; main=release=PyPI=6.4.63, CI #113
  green 18/18, Publish #64 green). Code: b-roll slots never
  cover the hook even when the transcript starts at an offset
  (hook window is relative to the first phrase, not t=3s);
  preview/approval frame extraction clamps the seek to the
  last frame's start (probe now exposes fps), so a time after
  the last frame PTS but before the duration extracts that
  frame instead of failing; the generated Blender script
  removes stale canonical frame_<digits>.png from an earlier
  longer render before rendering, after the same
  symlink/FIFO/hardlink refusals. Security: the FBX embedded
  texture scan is no longer ASCII-only -- traversal/UNC paths
  with non-ASCII segments (UTF-8 and UTF-16LE/BE), webp/ktx2/
  avif textures and drive-relative C:seg paths are refused;
  voice consent/provider plan refuse symlink/junction-to-UNC
  before any resolve()/exists() can touch SMB on Windows.
  Plugin/installers: install.sh and render-example.sh start
  with `set +x +v` so inherited SHELLOPTS=xtrace cannot print
  secrets before redaction (hook command prefixed `set +x;`
  too); the Mac one-liner pipes into
  `env -u BASH_ENV -u ENV bash` so a startup file cannot run
  before the installer. Docs: CLAUDE.md writer enumeration
  includes `batch`. Guards tests/test_audit_6464.py; 1686 tests.

## 6.4.63

- Audit loop, 9-front round (dashboard/docs/render clean;
  journey clean except the unpublished 6.4.62 pin). CI #112
  for 6.4.62 closed red only from two macOS jobs cancelled
  without a runner (16 success, 0 step failures); 6.4.62 was
  never released, 6.4.63 supersedes it. Security: ecosystem
  clone commands refuse a pre-planted symlink/junction at
  ../reelforge-companions or the destination (POSIX test -L,
  PowerShell LinkType) so the clone cannot be redirected
  through a link; quoted mtllib names with spaces are
  validated whole and actually read for texture refs;
  transcribe gains --model-revision (full 40-hex HF commit
  pin) and clears HF endpoint env overrides so the Whisper
  model always downloads from huggingface.co; doctor/Codex
  config disclose the planted-reelforge-binary risk of
  plain-name MCP resolution in untrusted folders.
  Plugin/installers: install.sh cleans PATH with builtins
  BEFORE the uname check (a planted ./uname ran first) and
  neutralizes inherited CDPATH/IFS/nounset; the QA hook
  cleans PATH with a builtin loop instead of tr/grep/paste
  resolved through the inherited PATH; redaction parity --
  keyword alphanumeric suffixes (secretKey=, passwordHash=,
  secrets=, token2=), credentials/cookies plurals, bare
  session=, whole Cookie header, quoted multi-word values,
  tab converted to space instead of deleted (Bearer<TAB>
  secret); env denylist adds RUBYOPT/RUBYLIB and
  GIT_TRACE/GIT_TRACE_PACKET/GIT_TRACE_CURL (brew side) and
  OPENSSL_CONF/OPENSSL_MODULES/SSLKEYLOGFILE/
  PYTHON_KEYRING_BACKEND (pip side, all copies + doctor);
  Render-Example.ps1 saves/restores FFREPORT like the rest
  of its environment and documents -NoProfile
  -NonInteractive. Code: callout anchor stays off wide
  close-up faces (left/below fallbacks); analyze
  estimated_edited_duration is clamped to the transcript
  span and sub-ms spans refuse at any offset; studio scenes
  no longer overlap on long overlapping words; MCP refuses
  lone-surrogate string ids instead of echoing them.
  Guards tests/test_audit_6463.py; 1676 tests.

## 6.4.62

- Audit loop, 9-front round (dashboard/docs/render clean;
  journey clean except the 6.4.61 pin window). CI #109 for
  6.4.61 went red on ubuntu/Python 3.14 only: deeply nested
  JSON (20000 levels) parses without RecursionError there, so
  a forged broll sidecar produced no sidecar_error -- explicit
  iterative depth cap (64) now refuses it on every platform;
  6.4.61 was never released, 6.4.62 supersedes it. Security:
  MTL `norm`/PBR map statements and filenames with spaces are
  validated whole (known options consumed, remainder checked);
  FBX external-path scan streams the whole file instead of a
  16MB prefix; voice join refuses a hardlinked output at plan
  time and in both platform setups. Plugin/installers: QA
  hook ReDoS guard (segment cap + reelforge token before the
  prefix regex); secret redaction parity -- access/refresh
  token, passwd/pwd/apikey/aws_secret_access_key, Cookie/
  sessionid, Digest response, private_key, auth, credential,
  single-quoted JSON, short URL path segments (sed chain
  split in two stages: BSD sed rejected the combined chain); PIP_USE_PEP517
  (+3 harmless PIP_*), FFREPORT and CURL_HOME warn+clear;
  documented PowerShell invocations gain -NoProfile
  -NonInteractive and Mac invocations drop BASH_ENV/ENV;
  doctor.md discloses HOMEBREW_ARTIFACT_DOMAIN/
  HOMEBREW_PIP_INDEX_URL. Code: QA parses PlayResX/Style only
  inside their ASS sections (duplicate PlayResX forged) and
  'ready' now also requires a measured captions file and a
  studio plan; 1-scene studio plans get a CTA; CMX/FCPXML
  exports carry segment zoom and refuse directory sources;
  ecosystem clones land in ../reelforge-companions/<repo>,
  outside the MIT tree; retakes validates known-field types
  and surrogate extras; motion counter/bar/kinetic/lower-third
  edges; prompt category is whole-word; scene seed reduced
  mod 2^31 with fixed duration format; pinned comment is a
  binary two-word question. Guards tests/test_audit_6462.py;
  1661 tests.

## 6.4.61

- Audit loop, 9-front round (CI #101 green 15/15 and publication
  consistent at 6.4.60 before the round; dashboard, docs, real
  render 1080x1920/-13.96 LUFS and PyPI journey clean). Fixed:
  GLB JSON-chunk buffer/image URIs are now validated like .gltf
  (malformed GLB refuses); OBJ/MTL external-reference checks are
  fail-closed past the size cap instead of prefix-validating a
  file Blender reads whole; atomic_media_output refuses a
  symlinked/junction ancestor itself (entry and replace time),
  matching atomic_write_text; ASS header size substitution is
  anchored so a font named like the style size is not replaced;
  installer PIP_<option> denylist completed (PIP_REPORT,
  PIP_DRY_RUN, PIP_PRE, platform/interpreter targeting,
  PIP_BREAK_SYSTEM_PACKAGES and the rest of the option surface)
  in install.sh, install.ps1, Setup-ReelForge.ps1 and doctor.md;
  publish workflow now refuses to publish a commit without a
  green CI run for that exact SHA; CI matrix adds Python 3.14,
  drops the unpinned pip self-upgrade and caps the render-smoke
  failure artifact at 7 days. Guards tests/test_audit_6461.py;
  1631 tests.

## 6.4.60

- Audit loop, 9-front round (CI #100 green 15/15 and publication
  consistent at 6.4.59 before the round; dashboard and real render
  clean, 1080x1920/-13.93 LUFS/QA 7/7; journey install from PyPI
  6.4.59 + doctor verified by the orchestrator). Fixed: Blender
  external-reference validation now reads the referenced .mtl
  (map_* traversal), refuses percent-encoded/scheme glTF URIs and
  scans FBX for embedded absolute/UNC texture paths, refuses
  linked models before any stat/read, bounded OBJ/glTF reads, and
  generated Blender frames must be regular single-link files;
  stat-through-link refusals for caption/overlay, b-roll base and
  music, voice output validated before any stat, consent manifest
  validated inside provider_plan (consent_verified), third-party
  voice provider install warnings, hook refuses linked cwd;
  ffprobe stderr control-stripped; installers warn+clear
  PIP_REQUIREMENT/PIP_EDITABLE/PIP_CONFIG_SETTINGS/PIP_SRC,
  redaction is case-insensitive with JSON and space forms
  (sh + PowerShell), raw pip output is printed redacted, the
  Microsoft Store stub is filtered before execution, Homebrew
  artifact/pip-index vars warn-only; agent scope honesty
  (qa/editor/voice-clone), doctor.md disclosure, VOICE.md
  fragment. Guards tests/test_audit_6460.py; 1619 tests.

## 6.4.59

- Audit loop CI repair: CI #99 for 6.4.58 fixed macOS (BSD sed
  redaction now masks x-api-key there) but failed the 3 Windows
  test jobs -- test_install_sh_redaction_actually_masks ran the
  install.sh sed chain via shell=True, which is cmd.exe on
  Windows, where the single-quoted script is passed literally
  and masking breaks. install.sh only ever runs under sh, so
  the test now runs the chain through sh (skipping if none).
  2 macOS jobs in #99 never got a runner (capacity). 1603 tests.

## 6.4.58

- Audit loop CI repair: CI #97 for 6.4.57 passed Windows/Ubuntu
  but failed the 3 macOS test jobs -- the install.sh secret
  redaction chain used BRE alternation (\|), which BSD sed on
  macOS does not support, so token/password/secret/client_secret
  and x-api-key values leaked unmasked there (Bearer/Basic still
  masked). The chain is now one sed command per keyword, portable
  across GNU and BSD sed, with a guard test asserting no \|
  alternation returns. 1603 tests.

## 6.4.57

- Audit loop CI repair: CI #96 for 6.4.56 failed 6 tests on every
  platform -- the version-pin assertions in
  tests/test_audit_6431_dashboard.py and
  tests/test_audit_6446_plugin.py were bumped locally but left out
  of the push manifest, so CI still expected 6.4.55 on surfaces
  already at 6.4.56. No functional code changed; this release
  carries the corrected pins (now 6.4.57) so main, tag, release
  and PyPI agree again and CI can close green. 1603 tests.

## 6.4.56

- Audit loop, 9-front round (publication consistent at 6.4.55 on
  main/tag/release/PyPI; docs front clean; real render executed by
  the orchestrator from the PyPI package after the subagent
  execution-risk lock: synthetic video, probe/plan/captions/render
  1080x1920, 5.33s, -14.04 LUFS, QA 4/4, approval sheet, frame
  inspected; user journey: clean PyPI install + doctor OK, rest
  blocked by the same lock; CI #95 for 6.4.55 still had macOS jobs
  queued at round time, one macOS Python 3.11 failure on attempt 3
  with no annotation -- this round's CI must close green).
  Security/code: voice consent creation now refuses a non-bool
  cloud_processing (the string "false" recorded cloud consent) and
  unknown/non-list providers, and validation refuses an unknown
  provider outright; QA caption-size check fails a forged ASS
  (non-finite or >512 fontsize, PlayResX outside 16-16384) instead
  of reporting an infinite legible size; `init` .gitignore covers
  .env*, consent.json and every media/voice-sample extension;
  QA hook never stats a UNC cwd (SMB/NTLM); 3D Blender script
  refuses .gltf/.obj external references (scheme, absolute or ../
  URIs) so a model cannot read outside its folder.
  Plugin/installers: secret redaction masks Bearer/Basic before
  Authorization (the token after `Authorization: basic` leaked),
  plus token/password/secret/client_secret with `:`/`=`, and strips
  C0/DEL control chars from displayed values (log spoofing), in
  install.sh, install.ps1 and Setup-ReelForge.ps1; PIP_NO_INDEX
  and PIP_LOG warned about and cleared in all three installers
  and disclosed in doctor.md; doctor.md now describes the
  fail-closed pin (latest only with REELFORGE_ALLOW_LATEST=1) and
  the full DYLD/LD list; macOS render-example clears the same
  DYLD/LD set; install.sh doctor hint uses the validated $BREW
  instead of bare `brew --prefix` (broken "/bin first" hint on a
  machine without Homebrew). Dashboard: builder prompt passes
  --source to plan like Block 1; PowerShell transcribe fail-fast
  lines only emitted for the PowerShell block.
  Guards tests/test_audit_6456.py; 1603 tests.

## 6.4.55

- Audit loop, 9-front round (CI green 15/15, run #94, commit
  05d18ba, before the round; publication consistent at 6.4.54 on
  main/tag/release/PyPI/Pages; real render passed end to end,
  1080x1920, -13.92 LUFS, QA 7/7; user-journey front blocked by
  the subagent execution-risk lock after installing from PyPI).
  Security/code: symlink/junction chains are followed as written
  before any stat, so a -> b -> UNC refuses like a direct UNC
  link (incl. \\??\UNC\ and \\\\.\UNC\ forms); voice consent
  binds purpose and provider -- `voice plan --purpose` must match
  the manifest, a provider recorded at consent time binds the
  plan, and cloud providers require consent recorded with
  `--allow-cloud`; OpenCV face detection pins its FFmpeg backend
  to the local protocol/format whitelist; the generated 3D page
  carries an SRI integrity hash for the pinned Three.js module
  and drops the unused addons import; `init` quotes the `cd`
  directory it prints. Plugin/installers: secret redaction also
  masks `Authorization: token ...`, `x-api-key:`/`api_key=` header
  values (token rule first, so the value cannot survive) in
  install.sh, install.ps1 and Setup-ReelForge.ps1, and the
  install.ps1 pip-config hint summary is redacted like the
  display; installers fail closed when the pinned version is not
  on the index yet (latest only with REELFORGE_ALLOW_LATEST=1);
  `probe:*` pre-approval removed everywhere (arbitrary-path
  reader) and scope notes now match each frontmatter (wildcard /
  exact-match / none); hook and install.sh clear DYLD/LD loader
  variables, MCP env-hygiene limit documented in .codex config.
  Dashboard/docs: builder prompt passes --edl/--captions to QA
  like Block 1, EN approval-pause label fixed, PowerShell
  fail-fast line emitted for the uncommented transcribe step;
  VOICE.md F5-TTS CC-BY-NC warning and OpenVoice install hint
  corrected; CLAUDE.md writer list completed (init, analyze -o,
  prompts-export -o, scenes export/preview -o, benchmark -o).
  Guards tests/test_audit_6455.py; 1585 tests.

## 6.4.54

- Audit loop, 9-front round (CI green 15/15, run #93, commit
  f5fdd8b, before the round; real-render front blocked by the
  subagent execution-risk lock, user-journey front ran render +
  cinema from the PyPI package; publication checked via
  CI/journey). Code/security: approval sheet CSP now allows its
  own relative frames (`img-src data: file:`); `os.replace`
  gains a Windows-lock retry (backoff 0.1s -> 2s, clear error
  after) shared by atomic text writes, media outputs and
  approval frame promotion, so a transient antivirus/indexer
  lock no longer discards a finished render; ecosystem joined
  install forms (`install_windows`/`install_posix`/`install`)
  verify the pinned commit (`rev-parse <pin>^{commit}`) before
  checkout and disable LFS smudge/process, matching
  `install_commands`; voice consent manifests must carry a
  parseable, non-future `issued_at` (1-day clock-skew tolerance)
  and an `expires_at` at most 366 days after issue; doctor
  capabilities always include `filter_complex`; scene preview
  HTML carries a Content-Security-Policy; installer secret
  redaction (install.sh/install.ps1/Setup-ReelForge.ps1) also
  masks tokens in URL paths, schemeless `user:pass@host` and
  `Bearer`/`Basic` credentials; `reelforge init` prints
  `reelforge probe input/source.mp4` (valid after the `cd` it
  instructs). Plugin/dashboard/docs: caption-qa skill
  pre-approves `reelforge probe` as its scope note promised;
  dashboard builder emits one `--edl` for `broll plan` and
  passes `--captions work/captions.ass` to QA so the caption
  size is measured in the generated ASS (Self-check card
  updated); README EN/PT enumerate the real 9 MCP tools
  (prompts search, scenes search/show, styles, benchmark,
  cinema templates, cinema plan, ecosystem catalog, stats);
  README.pt-BR render-example note translated. Guards
  tests/test_audit_6454.py; 1568 tests.

## 6.4.53

- Audit loop, 9-front round (dashboard/docs clean beyond bump;
  publication consistent at 6.4.52; render clean end-to-end;
  hardened workflows landed on main 2026-12-21, superseding the
  "CI red / workflows unpushable" status -- that text is removed
  everywhere). CI root cause found by reproducing the clean
  remote tree: render-example.sh lost its executable bit in
  snapshot publishing (documented form is now
  `bash scripts/macos/render-example.sh`) and .gitattributes
  forced CRLF on .ps1 against the anti-CRLF guard (now eol=lf).
  Security: safe_tool refuses a planted cwd ffmpeg in every
  dry-run builder; _check_distinct/require_distinct_output refuse
  symlink/junction-to-UNC before resolve(); broll scan and batch
  refuse linked roots; ecosystem install stops on any error,
  verifies the pin before checkout and disables hooks/LFS smudge;
  voice setup is one chained command per platform (check cannot
  be skipped before delete/write); probe/voice-qa wildcard
  pre-approval removed (arbitrary-path readers); Blender refuses
  linked model/HDRI and planted frame symlinks; approval/cinema
  HTML gets CSP; FCPXML refuses ../ traversal; sidecar/ffmpeg
  stderr stripped of control chars. Code: voice sample FIFO no
  longer hangs the hash; QA caption measure normalizes PlayResX,
  accepts decimals and ignores comment \fs; single long words
  keep the 48px caption floor (hard-break, extreme tokens refused
  naming the word); build_edl source_duration covers the last
  segment end; tracking formats aligned with probe. Journey:
  init prints the cd step and generates AGENTS.md + 3 modes;
  doctor warns about missing transcribe/claude/git; ecosystem
  --mode help explains the modes. Plugin: install.sh refuses
  non-macOS. Docs: broll --folder equivalence, voice scope parity,
  MCP 9 tools enumerated, prompt-bank provider/--edl. Guards
  tests/test_audit_6453.py; 1553 tests.

## 6.4.52

- Audit loop, first 9-front round (dashboard, docs, code, plugin,
  publication, CI, real render, security, user journey; publication
  clean at 6.4.51 -- main = release = PyPI verified live; CI #86 red,
  same known cause: hardened local workflows cannot be pushed through
  the GitHub integration (no workflows permission) while guard tests
  require them on the remote; Publish #54 green; dependabot PRs
  #6/#7/#8 open). Security: writer subcommands (plan, captions,
  title, studio, kinetic, motion, qa, retakes, cover, seo, export)
  removed from every plugin allowed-tools -- the :* wildcard cannot
  restrict -o paths, so a pre-approved writer could overwrite files
  outside the project; voice consent is now bound to the sample
  content (sample_sha256 + issued/expires, legacy/expired/swapped
  samples refused); voice setup revalidates output folder/file links
  and creates bracketed folders literally on Windows; generated 3D
  page CSP pinned to unpkg.com/three@0.160.0/. Code: ecosystem
  install gains install_commands + install_windows (PowerShell 5.1
  has no &&); mix SFX adelay delays all channels (5.1 cues no longer
  start early in surrounds); Blender script refuses Windows
  junctions; 3d shotlist/blender never stat through symlinks;
  cinema render announces the crossfade-discounted duration and
  --seconds help says per-scene/all-52. Dashboard/plugin/docs: FAQ
  gallery matches roadmap, agentes spelling, stars snapshot date,
  broll prompt carries --transcript, qa command includes the
  approval-sheet step, cinema skill pre-approves exact
  `cinema templates`, MCP env keeps PYTHONSAFEPATH only
  (PYTHONNOUSERSITE would hide a --user install from its own MCP
  server), caption groups break at pauses with uniform font size,
  consent field caps/UNC refusal, doctor duplicate-missing fix,
  voice join format whitelist, CMX basename, bare prompts/scenes
  default to list. Guards tests/test_audit_6452.py; 1538 tests.

## 6.4.51

- Audit loop (6 parallel fronts; publication clean at 6.4.50 --
  main = release = PyPI = Pages verified live; docs clean; CI #85 red,
  same known cause: hardened local workflows cannot be pushed through
  the GitHub integration (no workflows permission) while guard tests
  require them on the remote; Publish #53 green; dependabot PRs
  #6/#7/#8 open). 21 findings fixed. Code 10: CRITICAL broll/tracking
  SAR scale expression quoted (unquoted comma in max() made every real
  broll/tracking render fail in FFmpeg) + sar=0 guard incl. rotated
  variant; mix strips metadata/chapters like every other output;
  FCPXML asset name is basename and Windows absolute paths no longer
  leak on POSIX; text/JSON outputs refuse symlinked ancestors;
  read_bounded_text pre-checks link/junction (Windows O_NOFOLLOW gap);
  run_render executes the validated absolute ffmpeg (bare name =
  cwd search on Windows); voice work/ guard covers junctions; doctor
  caps tool output during the read and checks tpad/color filters;
  MCP oversized-line drain peeks the buffer before select. Dashboard
  6: builder prompt passes --analysis to QA and lists render under
  edl-clean; benchmark stars marked ~; print .dashVer black + scene
  preview hint hidden; caption gallery onload kicks redraw
  (reduced-motion); scene-more keeps keyboard focus; palette/lang
  label-in-name. Plugin 5: MCP servers (.mcp.json + Codex) run with
  PYTHONSAFEPATH/PYTHONNOUSERSITE; QA hook env parity with
  installers; proxy/CA/PIP_CACHE_DIR warn-only redacted in all
  installers + doctor disclosure; PYTHONPYCACHEPREFIX/DEVMODE/
  BREAKPOINT/LEGACYWINDOWS*/COERCECLOCALE cleared everywhere;
  doctor installer path single-quoted. Guards
  tests/test_audit_6451_{code_a,code_b,surfaces}.py; 1517 tests.

## 6.4.50

- Audit loop (6 parallel fronts; live publication still at 6.4.48 --
  main = release = PyPI verified; local 6.4.49 had not been published,
  so this round ships both rounds' fixes as 6.4.50; CI #84 red, same
  known cause: hardened local workflows cannot be pushed through the
  GitHub integration (no workflows permission) while guard tests
  require them on the remote; Publish #52 green; dependabot PRs
  #6/#7/#8 open). 67 findings fixed. Dashboard 8: print orphan
  selector (#sceneHint), .md links now GitHub blob URLs, live stats
  locale-formatted and reformatted on language toggle, placeholder
  contrast, palette hover/empty-state ARIA, animation loops stop when
  nothing is playing/on-screen and restart on toggle/intersection,
  copy fallback fixed-position/read-only, simulator minimal-mono
  Courier + karaoke highlight unified. Docs 7: benchmark
  approximations marked ~ (generator included), unpinned qualifier on
  every Codex/engine-only surface (AGENTS.md pin removed), studio
  lower-third/counter examples timed to their phrase, MCP 9-tool
  enumeration in both READMEs, AI-label reminder in all 3 FLOW modes,
  README doc links completed, Mac quick-start Git parity. Plugin/
  installers 6: PowerShell resolves py/winget/ffmpeg/ffprobe as
  Application only (session function/alias can no longer win), QA hook
  sanitizes inherited PATH and Python env, install.sh warns+clears
  GIT_* and DYLD_* redirectors, PIP_CERT/PIP_CLIENT_CERT warn-only
  everywhere, render-examples clear the full interpreter env list.
  Code 46: output-symlink refusal in cinema/mix/sfx/voice ancestors,
  tracking/broll metadata+chapter strip, progress bar grows with time
  (overlay slide), b-roll base setpts, ASS same-start words kept,
  init/batch directory validator, mix maps first video/audio streams
  only, motion grapheme-safe hard breaks, F5-TTS CC-BY-NC weights
  disclosed + commercial warning, CMX3600 source/record frame
  mismatch refused, retakes finite-JSON title/source + floor/ceil
  removals + union removed_seconds, studio NUMBER_RE no truncation +
  plan always ends with a CTA scene, FCPXML relative source URI (no
  CWD leak), FIFO/dir builder refusal, probe rotation side-data-first
  + ffprobe cap during read + format/codec caps, symbol glyph widths,
  invisible TTS chunks/roles dropped, kinetic safe-zone cap, cue
  sheet multi-kind + hit, Windows-forbidden input chars, component
  byte limit at dry-run, ENOTDIR messages, plan duration ceiling
  aligned, argparse abbreviations off, SAR zero-width floors, tiny
  tracking source refused, bounded error echoes, giant-int refusal,
  cinema player viewport, voice sample sanitization, dead stereo
  channel, consent pre-cap, callout border margin, MCP drain guard +
  nullable mode schema, QA scene-content check, distribute
  fullwidth/port domains, 3D title strip_c0, scenes explicit utf-8.
  Guards: tests/test_audit_6450_{core,modules,surfaces}.py;
  1491 tests.

## 6.4.49

- Audit loop (6 parallel fronts; publication clean at 6.4.48 --
  main = release = PyPI verified live; CI #84 red, same known
  cause: hardened local workflows cannot be pushed through the
  GitHub integration (no workflows permission) while guard tests
  require them on the remote; Publish #52 green; dependabot
  PRs #6/#7/#8 open). 59 findings fixed. Dashboard 6: copy/share
  label stale after language toggle; print residues (scene
  preview buttons, canvases, form controls, collapsed FAQ);
  roundRect/IntersectionObserver guards for older browsers;
  "uma timeline" grammar; scene-count live region verbosity;
  share-error fallback to copy. Docs 4: studio example no longer
  stacks competing text layers; retakes propose-not-apply
  qualifier; plugin route pins the engine to the plugin version
  (Codex/engine-only stays unpinned, now stated); CI claims
  qualified with the red badge, benchmark consent/photoreal
  qualifiers. Plugin/installers 6: Refresh-Path before the first
  Windows probe (relative-PATH planted binaries) with session
  PATH save/restore; render-example PATH/Python-env parity;
  HOMEBREW_* execution/mirror variables warned/cleared;
  allowed-tools scope honesty (wildcard does not restrict
  arguments/paths); doctor disclosure completed; voice --help
  pre-approved; hook QA reminder salvaged on >1MB payloads.
  Code 43: source metadata/chapters stripped from outputs;
  concat A/V drift normalized per segment; Windows drive-relative/
  ADS/reserved names refused on input too; junction-to-UNC
  revalidated; b-roll junction scan containment; repr blowup
  capped via reprlib; tracking detection cap during parse;
  symlink ancestors refused; FIFO/device inputs refused; probe
  bounded with named errors; SAR zero-width floor; output
  trailing-slash/mid-drive refused; read_bounded_text cap/
  encoding validated; filter-script materialization rollback;
  impossible outputs refused before expensive work; dangling
  symlink parent dry-run; all-unmatched b-roll warning;
  tracking deadband; Blender multi-object parenting; studio
  counter units/plurals; MCP closed-stream shutdown, oversized
  line deadline, schema caps, search truncation totals;
  voice output local-path + POSIX backslash; grapheme-safe
  hard splits; audio-mix forged path / cue-after-voice; QA
  vacuous passes (filler/CTA), CMX source_duration, FCPXML
  zero-frame refusal; motion short-word timing, invisible
  words, counter safe zone; b-roll sidecar truncation + split
  crop; transcript base offset; combining-only word; keep
  segments clamp/rounding; atomic render cleanup; CLI init/
  preview/transcribe messages; prompt search category/aliases;
  scene preview resize/DPR; cinema clean title; retakes
  removed_duration intersection + finite-JSON extras;
  distribute URL/hashtag/hook/cover width; ecosystem consent +
  stars_as_of; benchmark row-length invariant. Guard tests:
  tests/test_audit_6449_{dashboard,docs,plugin,ffmpeg,core,cli,
  modules_a,modules_b}.py; 1435 tests.

## 6.4.48

- Audit loop (6 parallel fronts; docs and publication clean at
  6.4.47 -- main = release = PyPI = Pages verified live; CI #83
  red, same known cause: hardened local workflows cannot be
  pushed through the GitHub integration (no workflows
  permission) while guard tests require them on the remote;
  Publish #51 green; dependabot PRs #6/#7/#8 open). Dashboard 2:
  print stylesheet still leaked light stat/kbd/demo text and
  interactive copy buttons; scene cards lacked the prompt-card
  category eyebrow style. Code 30: wide-glyph width model
  (m/w/@/%/& titles rendered off-canvas); tracking crop aspect
  anti-stretch + SAR floor; inaudible whoosh SFX band; b-roll
  unknown base duration; joiners/variation selectors preserved
  next to visible glyphs (composed emoji, RTL/Indic); Brazilian
  grouped numbers in the studio counter card; voice symlink
  pre-check on Windows + provider-plan filesystem blockers;
  falsy captions/music refused; invisible transcript/hook
  refused; forged b-roll catalog assets refused at plan time;
  cinema timeline drift accumulation + plan title/duration
  validation in the filtergraph; segments set/dict, -nostdin
  filename, verify-without-output, POSIX backslash retarget,
  edited_duration message order, ENAMETOOLONG named/truncated,
  atomic-output parent-is-file named, _quote_cmd Path; retakes
  kept-chain final survivor; MCP protocol errors uniform
  -32602 and oversized-UTF-8 reported as too large; motion
  fades scale to short events; filler bigrams ("you know") and
  wrapping punctuation; same-start word order preserved; error
  echoes capped; forged Segment named error; CMX3600 invisible
  title refused and approval title shown in the sheet body.
  Plugin 5: QA hook RecursionError + stdin cap in the wrapper;
  Windows installers drop relative PATH entries (parity with
  install.sh); PYTHONHASHSEED/PYTHONIOENCODING/PYTHONUTF8/
  PYTHONMALLOC/PYTHONWARNINGS cleared and disclosed; cinema
  skill/agent honest about transitions; render-example names a
  directory in place of a smoke output. Guards:
  tests/test_audit_6448_{code,dashboard,plugin}.py; 1310 tests.

## 6.4.47

- Audit loop (6 parallel fronts; docs and publication clean at
  6.4.46 -- main = release = PyPI = Pages verified live; CI #82
  red, same known cause: hardened local workflows cannot be
  pushed through the GitHub integration (no workflows
  permission) while guard tests require them on the remote;
  Publish #50 green; dependabot PRs #6/#7/#8 open). Dashboard 2:
  print stylesheet left gold/cyan/near-white text on white
  (badges, chips, selects invisible without background graphics);
  scene modal canvas squashed 9:16 previews on short viewports.
  Code 7: b-roll sub-ms slot generated a never-true enable window
  with a success exit; callout_anchor clamped a wholly-outside
  detection into a plausible anchor; empty/invisible caption
  words emitted blank SRT/ASS cues; approval-sheet title carried
  raw ESC/control chars into the HTML; short motion callout fades
  made rings/label invisible; title-card brand reserve counted
  one line for a two-line brand (subtitle overlap); cinema
  palette with >3 colours passed FFmpeg but broke the player.
  Plugin 7: PYTHONINSPECT (REPL hang), PYTHONVERBOSE and friends,
  PY_PYTHON* and PIP_EXISTS_ACTION/PIP_NO_COMPILE now cleared and
  disclosed in all installers; arch mismatch is INCOMPLETE
  everywhere (installers, Setup creation and check mode) and
  FFmpeg arch is verified (PE header on Windows, file on Mac);
  find_brew prefers the native prefix over a Rosetta brew on
  PATH; install.sh drops relative/empty PATH entries so a planted
  ./python3.12 cannot execute; winget pinned to --source winget;
  render-example warns before removing each work file; QA hook
  suppresses interrupted Bash renders and caps its stdin read.
  Guards tests/test_audit_6447_{code,dashboard,plugin}.py;
  1276 tests.

## 6.4.46

- Audit loop (6 parallel fronts; docs and publication clean at
  6.4.45 -- main = release = PyPI = Pages verified live; CI #81
  red, same known cause: hardened local workflows cannot be
  pushed through the GitHub integration (no workflows
  permission) while guard tests require them on the remote;
  Publish #49 green; dependabot PRs #6/#7/#8 open). Dashboard 5:
  scene-canvas initial aria-label stayed PT in EN; scene search
  erased the scenes.json failure fallback; tracking prompt did
  not fix the approval --source; palette had no empty state;
  cinema output was outside Block 2 verification. Code 11:
  title line wider than the fs18 floor refused; internal
  newlines collapsed in captions/kinetic (height caps); progress
  dots above the safe zone at the canvas floor; b-roll catalog
  whitelist fields type/cap validated; cinema scenes must follow
  the 0.5s-crossfade timeline in player and FFmpeg graph; voice
  output symlink refused; tracking detection wholly outside the
  frame refused; filter graph refuses overlapping segments and
  edited_duration disagreeing with them; remap_time sorts, caps
  and refuses overlaps; MCP notification-only batch is silent;
  approval frame pointing at a directory refused. Plugin 10:
  PYTHONSAFEPATH/-P everywhere (cwd modules could hijack the
  installers' Python); PYTHONUSERBASE cleared/disclosed; extra
  PIP_* vars cleared or warned redacted (PIP_PROXY warn-only);
  arch-aware ranked Python selection in all installers;
  persisted-PATH resolution simulated in Machine-then-User order
  (Windows) and reachable export-form profile lines only (Mac);
  QA hook fires with options before the render verb; relative
  PY/BREW canonicalized; reused .venv internal reparse points
  refused; render-example symlink cap and named errors;
  disclosures/quoting/scope notes; agent/skill tool alignment.
  Code/dashboard implementer subagents blocked by the
  execution-risk check; orchestrator applied those fronts
  directly. Guards tests/test_audit_6446_{code,dashboard,plugin}.py;
  1260 tests.

## 6.4.45

- Audit loop (6 parallel fronts; publication found local 6.4.44
  never published -- live main = release = PyPI = Pages at 6.4.43;
  this release supersedes both; CI #80 red, same known cause:
  hardened local workflows cannot be pushed through the GitHub
  integration (no workflows permission) while guard tests require
  them on the remote; Publish #48 green; dependabot PRs #6/#7/#8
  open). Dashboard 1: demo pause/resume aria-label used the raw PT
  title in EN mode -- now the visible translated title. Docs 4:
  test/check commands use python3 (Mac) / py (Windows), never bare
  `python` (missing on clean Mac, Store stub on Windows; prompt
  bank + dashboard prompts regenerated in place, old guards
  updated); Codex `.codex/config.toml` qualified as the clone
  route (own project = global MCP registration); caption-margin
  troubleshooting named a control the CLI does not have (style /
  MarginV); clean-Mac "both are missing" antecedent explicit.
  Code 6+1: probe SAR floor 1/16 (tiny ratios rounded to 0.0 that
  tracking refused) + component digit cap; surrogate output paths
  raise named ValueError, not raw UnicodeEncodeError; studio cue
  sfx/index caps and cue rounding onto the exact end refused;
  b-roll catalog path/license caps and match whitelist (forged
  extra fields dropped); SEO chapters relative to the first word
  (offset transcripts); shot_list duration floor 0.3s (shots
  collapsed to 0.0). Plugin 6: Setup-ReelForge resolves symlinks
  and validates the clone root; video-editing skill description
  covers the user's project; install.sh ranks every Python
  candidate by real version (generic python3 3.11/3.12 no longer
  loses to 3.13/3.14); macOS render-example skew advice no longer
  routes into INCOMPLETE; doctor Store-Python qualifier (rerun
  installs 3.12 via winget); install.sh final MCP quoting is
  fish-correct. Guards tests/test_audit_6445_{code,docs,plugin}.py;
  1220 tests.

## 6.4.44

- Audit loop (6 parallel fronts; dashboard and publication clean at
  6.4.43 — main = release = PyPI = Pages verified live; CI #80 red,
  same known cause: hardened local workflows cannot be pushed
  through the GitHub integration (no workflows permission) while
  guard tests require them on the remote; Publish #48 green).
  Code 9: ASS/SRT round-half-even zero-duration events, caption
  line cap by canvas height, tracking SAR (probe + display-space
  crop, rotation+SAR graph), remap_words zero-duration words kept,
  atomic_media_output refuses symlinks, MCP batch cap 100 + no
  nested batches, prompt/scene search trims whitespace, callout
  label safe zone includes block half, invisible subtitle/brand
  emits no empty Dialogue, doctor probes null filter +
  libwebp/libmp3lame/flac/libvorbis encoders. Docs 3: mix example
  music prerequisite, STUDIO retakes propose-not-apply cell,
  ARCHITECTURE/TRACKING-AUDIO/WINDOWS guide linked from both
  READMEs. Plugin 7: Setup namespaced commands require plugin
  install (check mode no longer false-green), Microsoft Store
  Python never a permanent install (install.ps1 + Setup), QA hook
  matcher covers MCP renders, hook no longer runs qa_reminder
  twice on empty success, render-example overwrite warning before
  removal, AGENTS.md pip pin, cinema-director skill namespaced +
  doctor Homebrew wording qualified. Guards
  tests/test_audit_6444_{code,docs,plugin}.py; 1184 tests.

## 6.4.43

- Audit loop (6 parallel fronts; publication clean at 6.4.42 —
  main = release = PyPI = Pages verified live; CI #79 red, same
  known cause: hardened local workflows cannot be pushed through
  the GitHub integration (no workflows permission) while guard
  tests require them on the remote; Publish #47 green). Code 34:
  dry-run JSON output-possible checks, doctor png/mjpeg/pcm_s16le
  encoders, forged Segment revalidation, SRT clamp + ASS same-start
  dedupe, visible font, C1/U+2028/bidi stripped everywhere
  (strip_c0 widened), fs18 floor refusals (counter/cover/callout/
  kinetic/bar last-row safe zone + animation scaled into event),
  scene/studio/3D visible+encodable, giant-input caps, retarget
  path normalization, atomic media mode after render (no setuid),
  tracking preset mismatch + mandatory source bounds + sorted
  smoothing, broll Unicode/2-char tokens + slot_duration floor +
  asset-only slot cap + end-exclusive overlay enable, retakes
  original-removal counting + source_duration cap, mix cue cap at
  generation, voice dash-option injection (--flag=value, ./sample),
  consent visible/caps, tone crest-factor QA, QA hook visible +
  CMX rounding 24h + FCPXML asset frames + approval frame cap,
  MCP JSON-RPC batch + params validation + capped echoes.
  Dashboard 3: builder geometry warnings match the real graph
  (punch/broll/tracking fit), kinetic x PiP warning on
  youtube/square, stateful aria-labels. Docs 3: callout-anchor
  library-only, retakes propose-not-apply, --render-timeout scope.
  Plugin 5: Setup Conda-base detection fixed + check-mode gate,
  doctor/tracking installer honesty, install.sh awk ENVIRON
  idempotence, smoke hardlink removal + symlink-chain loop,
  voice-clone consent exception. Guards tests/test_audit_6443.py +
  test_audit_6443_surfaces.py; 1137 tests.

## 6.4.42

- Audit loop (6 parallel fronts; dashboard, docs and publication
  clean at 6.4.41 — main = release = PyPI verified live; CI #78
  red, same known cause: hardened local workflows cannot be
  pushed through the GitHub integration (no workflows
  permission) while guard tests require them on the remote;
  Publish #46 green). Code 11: invisible format/bidi/tag and
  combining-only titles refused everywhere (strip_c0 widened),
  canvas floors for bar/kinetic/progress/cover/captions/title,
  lower-third/bar multi-line geometry refused instead of
  overlapping, counter steps adapt to short durations,
  atomic_write_text refuses FIFO/device/symlink targets,
  whitespace transcript segments/words no longer drop speech,
  FCPXML frame-quantized times + CMX 24h refusal + surrogate
  source named, voice surrogate/language-code/UTF-16 command
  limit, SFX whole-token cues + rounded delay, merged retake
  counter + merge rounding, self-check filler/hook caps.
  Plugin 8: install.sh EXPECTED defined on the ':'/newline
  scripts-dir path (INCOMPLETE exit 2), tool persistence exact
  login-profile segment only, PY pinned absolute before brew
  PATH changes, /doctor disclosure complete (unpinned fallback,
  profile rewrite, registry normalization, venv/Conda, ensurepip),
  MCP commands single-quoted in both installers, Windows
  render-example clone/symlink guard + venv-vs-PATH skew message,
  parent-dir link removal in both render-example scripts,
  tracking pre-approves doctor. Guards
  tests/test_audit_6442_{code,plugin}.py; 1105 tests.

## 6.4.41

- Audit loop (6 parallel fronts; dashboard and publication clean at
  6.4.40 — main = release = PyPI = Pages verified live; CI #77 red,
  same known cause: hardened local workflows cannot be pushed
  through the GitHub integration (no workflows permission) while
  guard tests require them on the remote; Publish #45 green).
  Code 7: doctor probes every filter the builders emit (17 more),
  cinema refuses invisible/unencodable titles, public builders
  refuse input == output, unknown duration no longer truncates via
  -shortest and sub-ms durations are named errors, forged Word
  revalidated, empty overlay_ass named, small motion canvases
  refused by name. Docs 2: remapped-SRT command complete with
  transcript/--edl everywhere (incl. prompt bank + dashboard),
  STUDIO approval sheet no longer claims safe zones/face check.
  Plugin 7: Windows Python choice collects launcher + PATH and
  prefers permanent 3.12/3.11, session-only PATH tools are
  INCOMPLETE (not false-green), -LiteralPath for bracket paths,
  extra installs target the interpreter doctor reports
  (python_executable), /doctor disclosure complete (winget admin
  retry/agreements, Homebrew must pre-exist, pip upgrade), reused
  Conda-based .venv INCOMPLETE, render-example removes symlinked
  outputs instead of truncating targets. Guards
  tests/test_audit_6441_{code,docs,plugin}.py; 1075 tests.

## 6.4.40

- Audit loop (6 parallel fronts; dashboard and publication clean at
  6.4.39 — main = release = PyPI = Pages verified live; CI #76 red,
  same known cause: hardened local workflows cannot be pushed
  through the GitHub integration (no workflows permission) while
  guard tests require them on the remote; Publish #44 green;
  dependabot #6/#7/#8 open). Code 6: approval stale-frame cleanup
  can no longer delete a source/EDL/output named cut-NNN.jpg in the
  frame dir, motion literal backslash-N stays inert and callout
  never slices an escape, CMX3600 refuses record in == out,
  crop_path caps during iteration, dry-run refuses directory
  outputs (extract-audio/mix sfx+render/cinema player+render/
  broll/tracking), forged unhashable studio job named. Docs 2:
  dry-run taxonomy includes mix sfx in 7 files (+ STUDIO/
  TRACKING-AUDIO), README --fit values are cover/contain/blur.
  Plugin 8: Setup executes plain `reelforge --version` (broken/
  stale shim no longer false-green), credential redaction masks
  ?query/#fragment in pip URLs, Conda treated as disposable
  environment, install.sh finds python3.13/3.14, Windows pip
  --no-input, /doctor discloses installer scope before consent,
  reference-superiority/distribution allowed-tools least-privilege,
  PATH persistence refuses separator/%VAR% paths. Guards
  tests/test_audit_6440_{code,docs,plugin}.py; 1036 tests.

## 6.4.39

- Audit loop (6 parallel fronts; docs and publication clean at
  6.4.38 — main = release = PyPI = Pages verified live; CI #75 red,
  same known cause: hardened local workflows cannot be pushed
  through the GitHub integration (no workflows permission) while
  guard tests require them on the remote; Publish #43 green;
  dependabot #6/#7/#8 open). Code 8: per-glyph width model
  (_text_units: CJK/fullwidth 1.0em, capitals 0.78, W 1.11) replaces
  len()*0.62 in captions/title/cover/motion/kinetic/callout, title
  card scales type with canvas height and refuses blocks overlapping
  the brand/safe zone, caption events clamp globally across groups
  (kinetic simultaneous words too), combining-mark-only search terms
  raise instead of returning the whole library, forged Segment
  zoom/start revalidated, doctor probes drawbox/boxblur/trim/atrim/
  apad/scale/crop/pad/split/asplit, cinema xfade offset in ms,
  `init .` names the project from the resolved folder, CMX3600
  refuses >999 events suggesting FCPXML. Dashboard 5: equivalent
  prompt pre-checks assets/music.mp3 before the pause, scenes.json
  fetch shape-guarded into the CLI fallback, modals lock body
  scroll, sceneMore label shows the real remainder PT/EN, Studio
  card lists all jobs. Plugin 8: Setup no false-green on PATH or
  version (check and -Install), fish_add_path --move, profile
  repair only touches marker-adjacent exports, Python selection
  prefers non-venv, curl|bash stdin protection (</dev/null,
  pip --no-input), credential redaction to the last @ in the token,
  PATH broadcast return checked, scripts candidate must be
  executable, QA hook fires through stdbuf/setsid/xargs/find -exec.
  Guards tests/test_audit_6439_{code,dashboard,plugin}.py;
  1007 tests.

## 6.4.38

- Audit loop (6 parallel fronts; publication clean at 6.4.37 — main =
  release = PyPI = Pages, verified live; CI #74 red, same known cause:
  hardened local workflows cannot be pushed through the GitHub
  integration (no workflows permission) while guard tests require them
  on the remote; Publish #42 green; dependabot #6/#7/#8 open). Code 7:
  title-card subtitle no longer overlaps multiline titles, bar-chart
  rows wrap inside the canvas, motion counter gains --decimals (R$ 89,90
  no longer rounds to R$ 90), motion callout gains --x/--y anchor,
  broll posting pruning preserves multi-token matches and honestly
  sets search_truncated, prompt/scene search folds accents
  (transcricao finds transcrição), blender --duration names its
  minimum and the generated script creates output/3d. Dashboard 4:
  equivalent prompt treats doctor as warning like the blocks, plans
  title/lower/kinetic before the approval pause and names the chained
  final file for preview/probe, demo pause buttons expose
  aria-pressed, keyboard focus survives top button and simulator play.
  Docs 4: Git in manual prerequisites (Windows without winget, Mac
  brew/CLT), --dry-run described per action not per subcommand,
  Whisper model download qualified, cinema list marked as examples.
  Plugin 3: install.sh credential redaction masks every URL (sed g),
  winget retry skipped when a working binary is shadowed by a broken
  shim (no pointless admin prompt), profile export flip-flop A/B/A no
  longer lets the old install win in new terminals. Guards
  tests/test_audit_6438_{code,plugin,surfaces}.py; 977 tests.

## 6.4.37

- Audit loop (6 parallel fronts; publication clean at 6.4.36 — main =
  release = PyPI = Pages, verified live; CI #73 red, same known cause:
  hardened local workflows cannot be pushed through the GitHub
  integration (no workflows permission) while guard tests require them
  on the remote; Publish #41 green; dependabot #6/#7/#8 open). This
  round also repaired the previous round's half-applied fixes, which
  had left 19 tests failing. Code: CLI path defaults are None again
  (empty-string defaults made the empty-flag validator reject commands
  run without the flag), cinema render no longer caps below its own
  52-template default, broll planning cap (512) split from the render
  cap (128, now naming the Windows command-line limit, plan warns past
  it), _require_video only refuses explicit audio-only probes, broll
  dry-run no longer needs downloaded assets, mix refuses a symlinked
  --sfx-dir before probing, drawtext escapes %, voice setup uses
  per-extension -Filter (Get-ChildItem -Include without -Recurse
  matched nothing, stale chunks survived). Dashboard: EN toggle now
  covers all 28 cinema demo titles and rebuilds the toggle aria-label
  from the translated title. Docs: OpenVoice template usage is one
  line (PowerShell-safe) and embeddings derive from --out-dir.
  Plugin/installers: QA hook fires behind wrappers with separate
  arguments (timeout -k/-s, env --unset/-C/--chdir, sudo
  --preserve-env, nice --, python -u/-X before -m), Setup removes a
  .venv missing Scripts\python.exe through the junction-safe path
  before recreating, resolved-check failures blame pip config
  target/prefix/root when reported, ensurepip invocation is the first
  occurrence again. Guards tests/test_audit_6437_{code,dashboard,plugin}.py;
  941 tests.

## 6.4.36

- Audit loop (6 parallel fronts; publication clean at 6.4.35 — main =
  release = PyPI = Pages, verified live; CI #72 red, same known cause:
  hardened local workflows cannot be pushed through the GitHub
  integration (no workflows permission) while guard tests require them
  on the remote; Publish #40 green; dependabot #6/#7/#8 open). Code 8:
  mix no longer cuts music/SFX when the voice ends before the video
  (voice padded to duration before amix), batch passes edited_duration
  like render, broll split rescales the presenter into the bottom half
  during the slot, voice setup deletes stale chunks and the plan names
  every chunk output (OpenVoice/ElevenLabs included), render with
  unknown duration no longer fails (progress-bar error names the flag),
  seo_pack sorts words, motion one-line fields collapse newlines,
  kinetic typography uses the shared word type guard. Dashboard 4:
  builder version gate carries the number and doctor warns instead of
  aborting the block, Linux defaults to the shell block, scene preview
  canvas matches the scene format, stats aria-label gets role=group.
  Docs 1: AUDIT-LOOP 16:xx placeholder filled. Plugin 6: caption-qa
  skill no longer pre-approves caption regeneration, PIP_NO_DEPS
  neutralized + pip config file surfaced + faster_whisper import
  verified in all three installers, Setup check mode reports core-only
  installs as incomplete (exit 2), install.sh profile-order repair
  survives latin-1, uses the last occurrence, writes atomically and
  fails loudly, QA hook fires in if/elif/while/until/case positions and
  timeout/caffeinate/nohup wrappers, macOS render-example .venv
  reinstall message fixed. Guards
  tests/test_audit_6436_{code,dashboard,plugin}.py; 916 tests.

## 6.4.35

- Audit loop (6 parallel fronts; publication clean at 6.4.34 — main =
  release = PyPI = Pages, verified live; docs clean; CI #71 red, same
  known cause: hardened local workflows cannot be pushed through the
  GitHub integration (no workflows permission) while guard tests
  require them on the remote; Publish #39 green; dependabot #6/#7/#8
  open). Code 9: short audio no longer fails/discards renders (apad +
  atrim duration matching in render/tracking/mix/broll; verify only
  rejects audio longer than video), broll render refuses zero matched
  assets and warns on partial matches, Windows command-line ceiling
  (~30k) in every builder, hook_first_3s/QA detail capped, voice
  provider_plan NFC/NFD + hardlink collision, motion geometry fits
  small canvases (lower-third scales, callout label clamped), tracking
  detect --dry-run validates the source, preview time capped at 7
  days, forged boolean flags and cue_sheet types rejected. Dashboard
  4: SEO chapters text matches 6.4.34 behaviour (first at 00:00,
  omitted when not YouTube-valid), builder agent prompt truly mirrors
  the command blocks (retakes before captions/studio, clean EDL for
  captions/studio/kinetic/broll/approval/QA/SEO, --studio in QA/mix),
  QA card no longer claims licence/AI-label/safe-zone/probe checks,
  MCP card sentence fixed. Plugin 7: install.sh profile order (brew
  shellenv before scripts export, wrong order repaired), pip
  unpinned-latest fallback only when OUR pin is missing (not a
  dependency without a wheel), PIP_TARGET/PIP_PREFIX/PIP_ROOT
  neutralized in all three installers, QA hook fires after
  then/do/else/{/! and --dry-run is a token not a substring,
  render-example always synthesizes fresh in work/ and warns before
  overwriting output, duplicate Git INCOMPLETE item removed, onboard
  drops unused Edit(work/**) pre-approval. Guards
  tests/test_audit_6435_{code,dashboard,plugin}.py; 884 tests.
## 6.4.34

- Audit loop (6 parallel fronts incl. CI; publication clean at 6.4.33
  — main = release = PyPI, verified live, About/topics Windows+Mac;
  CI #70 red, same known cause: hardened local workflows cannot be
  pushed through the GitHub integration (no workflows permission)
  while guard tests require them on the remote; Publish #38 green on
  the old workflow; dependabot PRs #6/#7/#8 open). Code 8: title/
  cover/cinema text shrinks inside the canvas (cover wrap counts the
  space, cinema drawtext fontsize scales, player fillText maxWidth),
  tracking crop no longer divides by a printed 0.000 span (dedup by
  rounded keyframe time), SEO chapters start at 00:00 and only emit
  when YouTube-valid (>=3 chapters, >=10s apart), EDL source check
  folds NFC/NFD + casefold, lower-third stays out of the bottom safe
  zone in square/youtube, cinema plan rules describe the real
  render/player honestly, remap_words keeps words crossing adjacent
  segments, API type guards name the offending field (prompts,
  retakes, broll, tracking, seo/studio/analyze/build_edl materialize
  iterables with caps). Dashboard 5: builder warns before commands
  that burn placeholders (pause label lists them), EN toggle covers
  kicker/shortcuts/block labels, comparison qualifies CI status with
  an Actions link, forced-colors title, chip groups labelled.
  Docs 4: voice QA gates list >=16 kHz + RMS, assets/broll creation
  in prerequisites, PT/EN README parity (top links + honest-status
  counts), stale CI run range removed from both READMEs. Plugin 9:
  install.sh Homebrew persistence keys on the exact shellenv line
  (precedence, not presence/substring), install.ps1 runs inside an
  invoked scriptblock (no leaked functions/variables under irm|iex),
  least-privilege qa/doctor/onboard commands and analyst/QA agent
  scope, PYTHONHOME/PYTHONPATH neutralized + custom pip index
  surfaced in all installers, pip "latest" fallback only for a
  missing pinned version (other failures keep the original error),
  registry CreateSubKey/dispose/ExpandString + expanded Machine-PATH
  shadow comparison, QA hook recognizes time/command/exec/nice/
  sudo-with-options/quoted assignments/& $rf and validates the
  Python candidate, render-example version parse fails loudly and
  the macOS script resolves symlinks. Guards
  tests/test_audit_6434_{code,dashboard,docs,plugin}.py; 852 tests.

## 6.4.33

- Audit loop (6 parallel fronts incl. CI; publication clean at 6.4.32
  — main = release = PyPI, verified live; CI #67 red, same known
  cause: hardened local workflows cannot be pushed through the
  GitHub integration (no workflows permission) while guard tests
  require them on the remote; Publish #36 green on the old workflow;
  dependabot PRs #6/#7/#8 open). Code 9+1: long words shrink/wrap
  inside ASS + kinetic canvas (counter/callout too), filter-script
  registry no longer leaks on over-long command refusal, b-roll scan
  skips assets the render refuses + sidecar tag length cap, MCP
  returns deep copies (tools/list, ecosystem modes), retakes rejects
  forged source_duration naming the field, literal backslash in
  transcripts neutralized (no ASS \N injection via SRT/ASS/kinetic),
  COM0/LPT0 reserved on Windows, plan_keep_segments caps during
  iteration + remap_words segment cap/overlap refusal (no quadratic
  fallback), --render-timeout refused with --dry-run, dead imports.
  Dashboard 8: Codex trusted-project note in clone route, builder
  prompt spacing/capitalization, EN copy-feedback for style chips +
  demo state, aria-live search counts, copy fallback restores focus,
  FAQ requirements (Python 3.11+ + FFmpeg on PATH), punch-in x
  tracking warning, installer card lists Git. Docs 2: --render-timeout
  scope is ten subcommands (transcribe: audio extraction only, not
  Whisper inference) in ARCHITECTURE + both READMEs, Git in the
  Windows Setup guide. Plugin 5: install.sh persists Homebrew
  shellenv, no longer shadows ~/.profile with a new ~/.bash_profile
  (fish XDG respected), winget retry verifies ffprobe too, pip env
  vars (PIP_REQUIRE_VIRTUALENV/PIP_USER/PYTHONNOUSERSITE) neutralized
  for installer pip calls, editor/cinema/voice agents get Write.
  Guards tests/test_audit_6433_{code,dashboard,docs,plugin}.py;
  793 tests.

## 6.4.32

- Audit loop (6 parallel fronts incl. CI; publication clean at 6.4.31
  — main = release = PyPI, verified live; CI #67 red, same cause as
  #64-#66: hardened local workflows still cannot be pushed through
  the GitHub integration (no workflows permission) while their guard
  tests are on main; Publish #36 green on the old workflow;
  dependabot PRs #6/#7 open/red and merging them would not satisfy
  the SHA-pin guards). Code 10: build_edl source_duration covers the
  padded last segment (FCPXML round-trip), tracking crop holds the
  first keyframe and dedupes timestamps, b-roll/mix refuse commands
  over the Windows command-line limit, words_from_data never drops
  speech silently (empty words no longer shadows segments), voice
  plan rejects --text with --script, xml_escape keeps astral chars,
  forged-field caps (EDL source/titles/scene fields), sub-ms
  durations rejected, probe ASCII digits, mix cue kind validated
  with path; ecosystem QA-loop iteration cap + 768 scenes. Docs 9:
  Git prerequisite in pip/Codex-clone branches, Codex agents
  qualifier, absolute-path discovery, honest-status CI-red note,
  caption pack defined, AGENTS title order, libass font qualifier,
  PT install comment, WORKFLOWS connectors renamed. Dashboard 4:
  SEO chapters wording, section-04 JSON lead, ecosystem license
  snapshot date, i18n copy-feedback. Plugin 6: reference-analyst no
  longer preloads the render-granting skill, install.ps1 irm|iex
  INCOMPLETE exit code, render-example.sh executable, install.sh
  relative ZDOTDIR/XDG, Codex trusted-project note, dependabot pip.
  Guards tests/test_audit_6432.py; 747 tests.

## 6.4.31

- Audit loop (6 parallel fronts incl. CI; publication clean at 6.4.30 —
  main = Latest release = PyPI; CI #64-#66 red because the hardened
  local workflows still cannot be pushed through the GitHub
  integration, which lacks the workflows permission, while their
  guard tests are on main; dependabot PRs #6/#7 do not fix it and
  should be closed unmerged once the SHA-pinned workflows land via a
  channel with that permission). Code: retakes no longer deletes an
  intact sub-0.12s segment, b-roll plan never emits overlapping or
  >512 slots, multi-word subtitle/brand/cover/callout text wraps and
  lower-third/counter/chart text shrinks to fit (WrapStyle 2),
  Blender 4 obj_import + HDRI extension validation, atomic media
  output preserves an existing file's mode, progress-bar requires a
  capped edited_duration, run_render refuses non-FFmpeg commands,
  CLI finite-number parsing outside argparse no longer tracebacks,
  crop keyframes validated against source bounds, malformed
  transcript words segments refused, word/font caps, Windows
  CONIN$/CONOUT$/superscript device names, voice --language
  validated and refused where the provider ignores it, MCP/benchmark
  registries no longer leak by reference, MCP arguments:null is
  -32602. Dashboard v54: section-12 order, builder agent-prompt
  clauses (tracking source/edl-clean, QA caption-size, kinetic
  impact, cinema title confirmation), palette toggle/focus, '/'
  shortcut guards, top button vs scene modal + print, simulator
  reduced-motion, keyboard-scrollable tables, trimmed search with
  separated haystacks, B-roll pause clause without QA, copy feedback
  live region (plus the previous round's 12 local dashboard fixes).
  Docs: easing qualifiers, QA-loop iteration ceiling everywhere,
  FLOW installer Git wording, PT/EN feature parity, PYTHONPATH test
  command. Plugin/installers: agent tools: are bare names with an
  honest Scope note (specifiers never restricted subcommands/paths),
  MCP plugin/user duplication disclosed, install.sh profile
  precedence (.bash_login/ZDOTDIR/XDG) + fish escaping + brew
  validated by execution + post-install Python validation,
  install.ps1 PATHEXT Machine-PATH shadow, hook timeout/Darwin CLT
  gate/JSON-validated py fallback, smoke-script version skew,
  Setup .venv file/junction preflight, consent wording, reelforge
  title pre-approved. Guards: tests/test_audit_6431_{code,dashboard,
  docs,plugin}.py; 733 tests.

## 6.4.30

- Audit loop (6 parallel fronts incl. CI; CI #63 + Publish #34 green at
  6.4.25, local 6.4.26-6.4.29 never published — GitHub/PyPI still served
  6.4.25; this release supersedes all four). Code: b-roll plan match
  cache + posting-scan budget with search_truncated, retakes bisect +
  candidate-generation budget, approval frame-path pre-validation,
  tracking loudnorm atrim + audio/video duration verify, b-roll scan
  token/field caps (scan->plan round-trip), sub-ms slot refusal, QA
  empty-dict inputs honoured, atomic output directory pre-check, SRT
  ASS-override escape, UTF-16 (PowerShell 5.1) JSON reads, cover/title
  un-wrappable word refusal, render-timeout giant-int, overlay cap,
  Haar detect downscale. Dashboard v53: QA review verdict pauses
  instead of failing Block 1, preview times cover lower-third/B-roll,
  approval pause lists broll.json and caption truth, prompt warnings
  mirrored, portrait 9:16 wording, [tracking] extra, doctor version
  check, music preflight, footer disclosure, palette scroll/focus
  trap, tooltip/aria-pressed sync, EN pipeline/share, claim
  qualifiers. Docs: README.pt-BR install parity, CINEMA render-scope
  qualifier. Plugin/installers: winget retry by execution, install.ps1
  ErrorActionPreference restore, hook UTF-8 stdin, install.sh pinned
  binary preference, quoted PATH shadow, example version probe. CI:
  checkout/setup-python SHA pins, persist-credentials off, publish
  concurrency/permissions, build/twine pins, dependabot, pip cache
  path. Guards: tests/test_audit_6430_{code,dashboard,surfaces}.py;
  671 tests.

## 6.4.29

- Audit loop (6 parallel fronts incl. CI; CI #63 + Publish #34 green at
  6.4.25, but local 6.4.26-6.4.28 had never been published — GitHub/PyPI
  still served 6.4.25; this release supersedes all three). 41 findings
  fixed. Code: retakes/b-roll quadratic scans bounded (inverted index,
  posting caps, search_truncated flag), tracking frame-dimension cap
  before OpenCV decode, --render-timeout on every rendering command
  (default 6h, stuck FFmpeg killed), batch NFC+casefold name folding,
  CLI utf-8 errors=replace, CalledProcessError empty-stderr guard,
  ffmpeg resolved via shutil.which, voice dump_plan validates before
  side effects, prompt registry returns copies, consent manifest
  bool/caps/strip_c0, invalid transcript segments are errors (no
  silent loss), per-command duration caps, CMX3600 title strip_c0,
  3D None paths normalized, MCP oversized-line drain cap, filter-path
  space escape. Dashboard v52: EN toggle really translates prompt
  categories/palette/toast/demo aria, builder equivalent prompt now
  instructs cinema/title/lower/kinetic/punch-in/progress, cinema cards
  show the full copied command, non-vertical preview uses
  --no-safe-zones, caption simulator timer guard, real buttons instead
  of role=button cards (keyboard a11y), footer discloses GitHub/PyPI
  stats fetches, Windows absolute-path example. Docs: render smoke on
  Windows/macOS/Ubuntu (not Ubuntu-only) + installer parse-only limit
  stated, CLAUDE.md first-interaction order and root-installer route,
  README.pt-BR structural parity with EN, absolute hero URL,
  allowed-tools argument-trust honesty, pyproject Documentation URL.
  Plugin/installers: install.ps1 Machine-PATH shadow detection,
  WM_SETTINGCHANGE broadcast after PATH write, winget user scope for
  Python/FFmpeg, venv installs report INCOMPLETE, doctor MCP-shadow
  logic corrected, reference-analyst scoped to analysis. CI: publish
  concurrency, removeprefix tag gate, twine check, pypa publish action
  pinned by SHA, workflow_dispatch main-only, pip cache, render-smoke
  failure artifacts. 635 tests.

## 6.4.28

- Audit loop (6 parallel fronts incl. CI; CI #63 green 7/7 and
  Publish #34 green at 6.4.25, but local 6.4.26+6.4.27 had never been
  published — GitHub/PyPI still served 6.4.25; this release supersedes
  both). 47 findings fixed. Code: tracking crop x/y cap + declared crop
  size, retakes threshold floor (0 deleted legitimate phrases), b-roll
  blank-license scan->plan round-trip, image2 sequence-pattern and
  control-char paths refused, sub-millisecond EDL segments refused,
  MCP prompt search matches CLI fields, duck threshold floor, caption
  grouping sorts words, title caps, --music regular file, no "-0"
  counter, kinetic cap during iteration, voice None paths refused,
  atomic_write umask lock, cinema player first-scene/gap validation,
  3D model extension validation, detections directory error, MCP
  docstring, b-roll sidecar_error keeps the reason. Dashboard v51:
  Mac install card + qualified Homebrew prerequisite, EN toggle labels
  survive builder changes (dynamic buttons translated), benchmark star
  dates scoped, Anthropic+OpenAI trademark footer, voice providers
  named local vs cloud, Codex own-project route, QA caption-size
  qualifier + builder flag, cinema/cover always-1080x1920 warning,
  palette aria-activedescendant, probe/verify naming, local-pipeline
  qualifier, simulator title at 16%. Docs: Homebrew/winget
  prerequisites stated, engine-before-MCP in AGENTS/ECOSYSTEM/
  WORKFLOWS, README.pt-BR route B order, STUDIO analyze->qa sequence,
  plugin route installs the engine, ecosystem-before-modes order.
  Plugin/installers: install.ps1 exit no longer closes an irm|iex
  session, user PATH written from the raw registry value (ExpandString
  preserved), install.sh persists PATH in the login shell's profile
  (zsh/bash/fish), three agents preload their skills, QA hook survives
  non-dict payloads and fires on sudo / -m reelforge.cli. CI:
  actions/checkout+setup-python v7 (Node 24, kills the deprecation
  warning), FFmpeg render smoke on Windows/macOS/Ubuntu, installer
  syntax job, Python 3.13 in the matrix, publish tag==pyproject gate
  + confirmed workflow_dispatch, permissions/timeouts/concurrency.
  581 tests.

## 6.4.27

- Audit loop (6 parallel fronts incl. CI; CI green 7/7 at 6.4.25, local
  6.4.26 had never been published — this release supersedes it).
  Code: voice sample file handle closed, forged B-roll catalog raises
  ValueError naming the field, symlink rejection explained consistently,
  bounded text reader is FIFO/TOCTOU-safe, approval frame cleanup never
  deletes user files, cinema title and tracking keyframe caps, explicit
  source_duration=0 rejected, hook words ordered, tiny duration and
  broken-FFmpeg doctor messages fixed, Blender empty-import guard,
  grade_filter allowlist, dead imports removed. Dashboard v50: builder
  tracking output basename matches the EDL source (was unrenderable),
  safe-zone wording corrected, EN builder labels reflect QA state,
  preview comment qualified. Docs: cinema demos qualified as canvas
  previews in both READMEs, STUDIO subcommands, Anthropic+OpenAI
  trademark note, audit-log limits moved to the top. Plugin: voice
  consent gate explained where cited, installers copy AGENTS+CLAUDE,
  doctor shows the Claude MCP registration, Setup honesty fixed.
  525 tests.

## 6.4.26

- Audit loop (6 parallel fronts incl. CI; CI green 7/7 and publication
  clean at 6.4.25; dashboard/docs/code/plugin found 44 issues).
  Code: remap_words and plan_broll no longer quadratic inside their
  caps (bisect + inverted token index), tracking detect validates the
  container format before OpenCV (playlist disguise refused), frame
  cap and empty-cascade check, case-insensitive output=input guard,
  approval frame traversal + validate-before-promote, filter-script
  registry never silently discards pending graphs and materializes
  twice, giant-int OverflowError becomes ValueError naming the field,
  tracking rotation with explicit dimensions, streaming caps in
  batch/transcribe, mix --sfx-dir symlink refused, voice QA FIFO /
  TOCTOU-safe regular-file reads, empty studio/captions/kinetic
  refused, b-roll sidecar types + unreadable-folder warning + asset
  extension whitelist, Path/unhashable API robustness, UTF-16 name
  limit, MCP extra-arg rejection, broll --folder/--catalog conflict,
  three_d accent and distribute --niche now effective, EDL render
  segment cap, init validates before side effects. Dashboard v49:
  PowerShell try/finally, B-roll license manifest before the approval
  pause, fear/greed demo fits, narrow-viewport modal/grid, honest
  lang + translated aria/builder labels, accessible palette,
  aria-pressed/current, accent-folded search, honest copy feedback,
  guarded localStorage, noscript/print/reduced-motion, qualified
  face/privacy claims, unambiguous Codex install card. Docs: Codex
  clone vs own-project routes separated, clean-machine quickstarts,
  raw AGENTS/CLAUDE source, Windows Git prerequisite, orchestrator
  Claude-only, manual install check prompt, studio captions/approval
  order. Plugin: dead Write()/Glob() permission rules replaced with
  Edit()/Read(), claude mcp add --scope user + project-shadow warning,
  namespaced agent skills, Git-without-winget no longer aborts,
  broken-shim shadow diagnosis, ~/.zprofile persist failure is
  incomplete, onboard/voice-consent not pre-approved, FFmpeg
  capability remediation, honest script messages. 500 tests.

## 6.4.25

- Audit loop (6 parallel fronts incl. CI; CI #62 green 7/7 and
  publication clean at 6.4.24 — GitHub main = release = PyPI; the
  other four fronts found 44 issues). Code: playlist/container
  inputs (HLS/ffconcat disguised as .mp4) now blocked by a
  protocol+format whitelist on every user `-i`, predictable
  filter-script symlink write (random placeholder + mkstemp O_EXCL +
  cleanup), PowerShell `&` for spaced executables, Windows invalid
  chars/ADS/drive-relative names, atomic-media symlink race (private
  0700 staging dir) and umask-respecting text writes, approval sheet
  512-frame cap with staging (no half-new frames, stale frames
  removed), caption clamp at cut edges, SRT markup/bidi escaping,
  doctor Python/AAC/filter capabilities + broken faster-whisper
  import, transcribe model allowlist + streaming caps, plan/render/
  mix/tracking validation (video required, duration agreement,
  caption file type, SFX target distinct from inputs, rotation-aware
  crop, future detections), bounded regular-file JSON reads, retakes
  linear sweep, WAV QA caps/block stats, voice plan setup commands,
  b-roll scan symlink/caps + slot validation, cinema player plan
  validation, MCP version negotiation + BrokenPipe, approval frame
  URL rejection, scene seed and motion text caps. Dashboard v48:
  scene-card plain click, B-roll×fit and mix-without-studio builder
  warnings, scene search over displayed fields, pipeline/transcribe
  claim qualifiers. Docs: benchmark star-refresh scope (doc +
  generator), English-always and guarantee claims removed, PT doctor
  step, dependency-free qualifiers, studio approval/QA steps, prompt
  OS-neutral aliases, absolute-path Codex MCP everywhere. Plugin:
  invalid YAML frontmatter quoted (11 files), install.sh venv-by-
  prefix detection + ffmpeg-by-execution + quoted MCP paths, hook
  `python -m reelforge` + failed-render silence, Setup check-mode
  version+doctor, scoped Glob in agents. 439 tests.

## 6.4.24

- CI fix for 6.4.23 (CI #61 red on all matrices): the new guard tests
  assumed FFmpeg on PATH in unit jobs (filter-script materialization
  now stubs the PATH check) and the doctor tests' fake subprocess.run
  intercepted macOS platform.platform()'s sw_vers call (now stubbed).
  No product behavior change; supersedes 6.4.23, whose PyPI publish
  already succeeded.

## 6.4.23

- Audit loop (6 parallel fronts incl. CI; CI #60 and Publish #31 green
  at 6.4.22, publication in sync; the other four fronts found 40
  issues). Code: `tracking render` with audio was 100% broken (the
  graph overwrote the `-filter_complex` token), doctor now fails on a
  broken FFmpeg or missing libx264/libass/gradients/loudnorm/
  sidechaincompress, retakes detection is no longer quadratic,
  filter graphs over ~24k chars go through `-filter_complex_script`
  (Windows 32k command-line limit), remaining UNC/size path
  validation (captions overlay, tracking detections, broll catalog,
  voice script, init/batch validate before any mkdir), ignored flags
  rejected (captions SRT style flags, `scenes list <arg>`, unknown
  prompt category, tracking --source + dimensions), EDL from another
  video rejected, forged-JSON RecursionError and cumulative word cap,
  HTML player `<!--<script>` title break, fit contain/blur with zoom,
  MCP falsy mode, Windows reserved media names, cinema title cap,
  FCPXML validation, voice join chunk protection, corrupt SFX
  regeneration, forged ffprobe tolerance, public-API type checks.
  Dashboard v46: builder fail-fast that actually fails fast
  (PowerShell `$LASTEXITCODE` checks + preference restore, Mac
  subshell), QA-off pause honesty, generated equivalent agent prompt,
  one install order, safe preview time, PiP/title overlap warning,
  caption gallery text fit, 3D/voice claim qualifiers, nested
  interactive accessibility, prompt-bank provider-privacy qualifier.
  Docs: b-roll keyword/token honesty (not semantic), QA targets not
  measured evidence, studio checklist wording, voice consent
  procedural qualifier + join paths, PT flow parity, Portuguese-first
  scope, zero-dependencies-in-the-core, chapters shipped, module map.
  Plugin/installers: PowerShell allowed-tools parity for
  Windows-without-Git-Bash hosts, unrestricted Grep removed from
  agents, honest MCP/PATH reopen guidance, Setup check-mode no
  longer false-green, git/ffmpeg executed not just found, agent
  tools match their bodies (orchestrator ecosystem/doctor,
  reference-analyst probe/preview, skills frontmatter), doctor
  failure preserves instructions + INCOMPLETE summary, venv-on-PATH
  detection, junction-safe .venv removal, hook stdin buffering,
  brew failure guidance, ffprobe check on Mac example.
## 6.4.22

- Audit loop (6 parallel fronts incl. CI; CI #59 and Publish #30 green
  at 6.4.21, publication in sync; the other four fronts found ~50
  issues). Code: FFmpeg `-nostdin` + stdin DEVNULL everywhere (a stray
  `q` truncated renders with rc=0), atomic media outputs (temp sibling
  + verify + replace; failure no longer destroys the previous good
  file), PowerShell quoting without comma/@, transcribe validates
  before writing, UNC/empty/NUL paths rejected, tracking detect path
  validation + isOpened, approval/preview symlink refusal, broll
  sidecar distinct, mix validates before synthesizing SFX, MCP
  survives malformed lines (-32700), probe video_duration drives
  segment checks, C0 stripping in ASS/SRT/motion, retakes EDL
  validation, atomic_write mode/prefix/reserved stems, irrelevant
  flags rejected per action, plan input-existence warnings, collection
  caps, forged-dict injection guards, QA never "ready" without
  analysis, `analyze -o`, `seo --edl` remap, cinema fontfile discovery.
  Dashboard v45: builder in two fail-fast blocks with approval pause,
  no stacked brand/lower-third/caption defaults, wired graph
  (analysis/catalog/SEO remap/preview/tracked approval), honest
  prompts, karaoke-box simulator box, accessibility (tblwrap,
  scroll-margin, keyboard, reduced-motion, modal focus), demo/chip
  copy honesty, I18N buttons, doc/repo links. Docs: Codex global route
  copies AGENTS.md+CLAUDE.md, agent-provider privacy qualifier,
  honest smoke-test status, [tracking] extra documented, pip
  PATH/PEP 668 warnings, Git in installer descriptions, surpass
  qualifiers, app-neutral hero. Plugin/installers: resolved-path +
  version verification (no stale-CLI shadowing), PATH prepend,
  clean-machine pip commands, Setup Python preference, VIRTUAL_ENV
  handling, winget Git user scope + INCOMPLETE exit 2, macOS git_ok,
  least-privilege allowed-tools, quote-aware QA hook + PowerShell
  matcher, pip upgrade only when needed, extra ceilings. 313 tests.

## 6.4.21

- CI fix for 6.4.20: the atomic_write mode-preservation test asserted
  POSIX mode bits (0o640/0o644) on Windows, where st_mode reports
  0o666 — CI red on windows-latest Python 3.11/3.12 only. Mode
  assertions are now POSIX-only; content + fsync asserted everywhere.
  Dashboard v44. 225 tests.

## 6.4.20

- Audit loop (6 parallel fronts incl. CI; CI and publication clean at
  6.4.19, the other four fronts found 56 issues). Code: voice QA stereo
  ratios/RMS, retakes threshold floor, overlapping words truncating the
  plan, EDL order/overlap validation, MP3 cover art probed as video,
  network-protocol inputs refused (SSRF), init symlink write-through,
  mix cue validation before synthesis, short B-roll looping to fill the
  slot, loudnorm no longer stretching audio +0.1s, malformed-JSON errors
  naming file/field, approval-sheet URL quoting, motion chart safe-zone
  cap + pt-BR number format, cinema plan duration = render duration
  (crossfade accounted), MCP NaN/notification/type/cap hardening, SEO
  hook sanitization, numeric ceilings, output-extension validation,
  atomic_write preserving mode + fsync, caption MarginV raised above
  the 22% bottom safe zone (460-520). Dashboard v43: cinema/scene
  canvas previews labeled illustrative (not engine output), voice FAQ
  consent honesty, builder kinetic/mix off by default + clean-machine
  sequence, EN toggle nav complete, palette dedup/order, style chips
  no longer overwrite the final. Docs: PT-BR parity (142->320 lines),
  Setup PATH step, unittest discover (bare form ran 0 tests), surpass/
  privacy qualifiers, --dry-run scope list, Codex global MCP route,
  clean-machine order, no install-time promise. Plugin/installers:
  duplicate Git block removed, macOS git stub validated by execution,
  venv PATH not persisted, empty user PATH, ensurepip PS 5.1 guard,
  [tracking] extra + pinned consent-gated pip instructions,
  least-privilege allowed-tools per command/agent/skill, hook py
  fallback, example scripts no longer overwrite real work, Python
  3.12/3.11 preference. 225 tests.

## 6.4.19

- Audit loop (6 parallel fronts incl. CI, none clean). CI was RED on
  Python 3.11 (all OSes): a PEP 701 nested-quote f-string in qa.py is
  SyntaxError before 3.12 despite requires-python >=3.11 — fixed, with
  a textual guard (ast feature_version does not catch it). Code:
  renders can no longer false-succeed (EDL/slots beyond the source,
  audio-only source, empty output MP4 all error; output probed after
  every render), hardlink output=input destruction closed
  (os.path.samefile), 3d/voice output collisions, voice QA EOFError
  traceback + stereo right channel ignored, utf-8 explicit in
  subprocess/stdin/stdout (Windows cp1252), atomic text writes
  (surrogate JSON truncated existing files), cover dropping words,
  empty title/motion text, b-roll zero-length slots + malformed
  catalog, preview partial side effects + frame name collisions,
  FCPXML control characters, bool timings, cinema template stripping,
  MCP required arguments, dry-run missing-file honesty, fps/volume
  caps, SEO skeleton hashtags. Dashboard v42: builder retakes
  output=input, approval/tracking on the wrong timeline, caption
  gallery safe zones/mono/karaoke, cinema/cover honesty, nav/palette,
  pipeline preview-before-render. Docs: --dry-run scope, Mac quick
  start clone, FLOW installers, README plugin commands, PATH parity,
  privacy/hook/voice-QA/surpass qualifiers. Plugin/installers: PS 5.1
  probe NativeCommandError on clean Windows, QA hook Store/CLT stub
  guard + per-segment dry-run/help, install.sh real executable
  location + hard PATH failure, Git prerequisite, executable Codex
  MCP step, least-privilege Read/Write + agent tools, namespaced
  agents/skills, /remake mode pin, preset propagation, complete
  voice/caption-qa/transcribe commands, skills allowed-tools,
  installer version pin (plugin/CLI skew), ensurepip/venv, PATH
  merge/dedupe, example-script guidance. 166 tests.

## 6.4.18

- Audit loop (5 parallel fronts, none clean). Code: PowerShell
  paste-quoting allowlist (metacharacters `;`/`&`/`$(...)`/backtick
  executed on paste), every command now refuses output = any of its
  inputs (mix/render/broll/retakes/voice/tracking/batch collisions),
  `--dry-run` honored by cinema player, broll scan/plan and tracking
  (it wrote files), `broll render --mode` honored, `--style` + `--grade`
  is an error instead of silent precedence, finite/range validation
  for detections, B-roll slots, mix parameters and EDL durations
  (NaN/Infinity reached FFmpeg graphs), voice WAV QA measures real
  samples (forged headers passed), dash-prefixed paths with separators
  fixed in every builder, EDL normalized in approval/export/QA,
  clear errors for missing flags, MCP argument types validated,
  `benchmark_markdown()` identical to docs/BENCHMARK.md. Plugin/
  installers: `/doctor` no longer sends Windows users to an editable
  install inside the plugin cache without `[transcribe]`;
  onboard/doctor `allowed-tools` no longer pre-approve any
  `git clone`/`pip install`/PowerShell (consent prompt restored);
  install.sh probes Homebrew prefixes on a clean Mac, pins
  python@3.12, persists PATH in ~/.zprofile; both installers fall
  back to the core package with a clear warning when `[transcribe]`
  cannot install; install.ps1 verifies ffmpeg/ffprobe after winget;
  QA hook regex matches quoted `reelforge.exe` and
  `python -m reelforge render`, never errors the Bash chain;
  `.gitattributes` for Windows/Mac line endings; PEP 639 license.
  Docs/dashboard: `render --style` honestly applies the color grade
  only, Windows plugin install steps completed and namespacing
  qualified, Mac quick start de-duplicated, OpenVoice converter
  template added to VOICE.md, COMPARISON/dashboard stars aligned to
  the 2026-12-18 snapshot, QA card no longer promises MP4 checks,
  builder labels name required assets, share card image added.
  Dashboard v41, 144 tests.

## 6.4.17

- Audit loop (5 parallel fronts, none clean): `mix` without music always
  failed (unconnected sidechain key) and silent video + looping music
  never ended; empty EDL rendered the whole video; `--fit blur` was
  ignored with an EDL; PowerShell paste-quoting used cmd.exe rules
  (`$(...)`/`$HOME` would execute/expand); dash-prefixed outputs broke
  builders; malformed EDL (NaN/inf/inverted/zoom) reached FFmpeg;
  `plan --duration` invented time; BOM JSON rejected; `--dry-run`
  synthesized SFX; `cinema plan -o cinema.mp4` wrote nothing; preview/
  kinetic/qa/voice false successes; commands overwrote their own input;
  MCP died on a non-string method; tracking crop could be 0px and its
  expression could exceed the Windows command-line limit; Blender
  `--duration` ignored; voice chunks could exceed 240 chars and the
  join list was never emitted; B-roll did not normalize the base to the
  preset; slugify mangled pt-BR. Plugin/docs/dashboard: `/doctor` is
  Claude Code's built-in — plugin commands are namespaced
  (`/reelforge-claude-code:doctor`) everywhere now; install.ps1 crashed
  when the user PATH variable did not exist; installers now include the
  `[transcribe]` extra and install.sh warns when `reelforge` is off
  PATH; orchestrator no longer promises impossible delegation; README
  images/links are absolute so the PyPI page renders; dashboard builder
  lower-third checkbox controls the lower third, meta/share no longer
  claim 868 playable scenes (768 playable + 100 briefs), minimal-mono
  demo matches the real render. Dashboard v40, 111 tests.

## 6.4.16

- Audit loop (5 parallel fronts; publication front clean, PyPI/GitHub
  were in sync at 6.4.15): MCP `reelforge_cinema_plan` had swapped
  arguments (100% broken) and the MCP server died on one invalid line
  and ignored `ping`; `reelforge init` silently overwrote an existing
  CLAUDE.md/.gitignore (now refuses without `--force`); voice-clone
  commands were generated unquoted (shell injection via script text);
  ASS/SRT injection via cover title, `--font` and word newlines;
  subtitle paths with apostrophes/colons/brackets broke the render
  (two-level FFmpeg escaping, verified live); `--dry-run` quoting was
  Windows-only on Mac; tracebacks replaced with clean errors; nan/inf
  and out-of-range numbers rejected; batch output collisions and
  one-bad-file aborts fixed; malformed transcript/sidecar JSON handled;
  tracking/mix work with silent base video; FCPXML/approval-sheet
  escaping; documented commands that argparse rejected (`voice qa`,
  `captions --edl`, studio) fixed; dashboard builder now emits a
  coherent dependency graph (overlays applied, final file probed),
  style chips copy complete commands, EN toggle and palette fixed;
  installers persist PATH, check exit codes, accept the `py` launcher
  and state the plugin install step; QA hook emits additionalContext.
  Dashboard v39, 93 tests.

## 6.4.15

- Audit loop: test counts disagreed across surfaces (dashboard badge
  and README said 74, README.pt-BR said 75, suite ran 75, +1 guard = 76) because the
  consistency guard hard-coded the stale README figure. Counts synced
  and the guard now derives the real suite size via the unittest
  loader and checks every surface against it. Dashboard v38, 76 tests.

## 6.4.14

- Audit loop: `blender_script` interpolated the user title raw into the
  generated Blender script's docstring, so a title containing triple
  quotes injected arbitrary Python into a file the user runs in Blender;
  the scene preview HTML interpolated title/palette/camera raw; and the
  missing-FFmpeg error told Mac users to run the Windows PowerShell
  setup. Titles now travel as `repr()` data, preview fields are
  HTML-escaped with numeric seed/duration, and the FFmpeg hint is
  platform-aware (install.sh/brew on Mac). Consistency guard added.
  Dashboard v37, 75 tests.

## 6.4.13

- Audit loop: the cinema engine interpolated the user title raw into the
  FFmpeg drawtext filter, so a title with an apostrophe (L'Oréal) or a
  colon (Produto: lançamento) made FFmpeg reject the whole graph; the
  cinema and 3D HTML players also interpolated the title raw into
  `<title>` and the inline JSON. Titles are now escaped for drawtext
  (`\`, `'`, `:`, `%`), HTML and inline script, and the 3D accent color
  is validated as a hex value. Consistency guard added. Dashboard v36,
  74 tests.

## 6.4.12

- Audit loop: the 100-brief prompt bank is marketed for Windows and Mac but
  contained zero Mac prompts — the quick-start doctor/example briefs and the
  whole "Windows e apps desktop" category were Windows-only, and the example
  smoke script existed only as PowerShell. Briefs are now OS-neutral
  (PowerShell/winget vs Terminal/brew, install.ps1 vs install.sh), the
  category is "Windows, Mac e apps desktop", and
  `scripts/macos/render-example.sh` mirrors the PowerShell example.
  PROMPT-BANK.md and the dashboard prompt data regenerated; consistency
  guard added. Dashboard v35, 73 tests.

## 6.4.11

- Audit loop: dashboard sections 12 (ecosystem) and 13 (flow) used a plain
  "12 ·" heading instead of the gold number span every other section has,
  so they rendered unstyled and lost the number in the EN toggle. Fixed +
  consistency guard (every dashboard h2 carries the numbered span).
  Dashboard v34, 72 tests.

## 6.4.10

- Audit loop: the v6.4.9 Codex fix missed variants — README.pt-BR still
  said AGENTS.md + .codex/config.toml load "modos, agentes e MCP", the
  3-mode slash commands and Mac quick starts were presented for Codex
  too, ECOSYSTEM/FLOW/WORKFLOWS/ROADMAP and dashboard sections 12/13
  described Claude Code subagents/orchestrator/hook without the
  Claude-only qualifier, and plugin/marketplace descriptions implied
  15/6/6 in both apps. The 100-prompt bank (sold for Claude Code or
  Codex, Windows and Mac) still opened with Claude-only slash commands
  and backslash paths; generic briefs are now app-neutral with forward
  slashes, the Windows category is Windows-scoped for both apps, and
  prompts-export states both apps. Restored .github/workflows/
  publish.yml locally (it existed on GitHub since 2026-12-16; the
  v6.4.4 "no publish workflow" claim came from the incomplete local
  checkout) and dashboard PyPI card now states release-triggered
  Trusted Publishing. Dashboard v33, 71 tests.

## 6.4.9

- Audit loop: Codex Desktop surfaces no longer claim the Claude Code
  plugin's 15 slash commands, 6 skills, 6 agents and QA hook — Codex
  loads AGENTS.md (3 modes/rules) + MCP via .codex/config.toml.
  README layout puts the QA hook in hooks/. Dashboard v32, 70 tests.

## 6.4.8
- Audit loop: cross-platform docs no longer show Windows-only examples — STUDIO.md full-render block ran `.venv\Scripts\reelforge.exe` with backslash paths; VOICE/TRACKING-AUDIO/CINEMA/SCENE-LIBRARY/MOTION-BROLL-3D used PowerShell fences and backslash paths a Mac user cannot paste (the v6.4.5 fix had covered only the dashboard builder). Now plain `reelforge` + forward slashes, valid in PowerShell and the Mac terminal. README Install gains the Mac one-command (`install.sh` via curl) next to the Windows one; README.pt-BR install.sh bullet corrected (Python 3.11+ + FFmpeg via brew + pip install, not FFmpeg only) and Mac quick start added. Consistency guard for cross-platform doc examples. Dashboard v31, 69 tests.

## 6.4.7
- Audit loop: plugin manifest now actually loads the components — `plugin.json` declares `commands`/`skills`/`agents` paths into `.claude/` (Claude Code only auto-discovers those at the plugin root, so a plugin install previously loaded none of the 15 commands / 6 skills / 6 agents) and no longer re-declares `hooks/hooks.json` (loaded together with the auto-discovered file, the QA hook fired twice). Fresh-machine installers skip the Microsoft Store python stub and require Python 3.11+ (install.ps1, Setup-ReelForge.ps1); install.sh checks the python3 version (macOS ships 3.9) and calls brew's python3 by path. Dashboard v30: search finds Ecossistema/Fluxo, comparison CI Windows/Mac/Linux, exact agent names. 68 tests.

## 6.4.6
- Audit loop: fresh-machine installers fixed to match the one-command claim — install.ps1 now accepts winget agreements and refreshes PATH after winget (plus the pip --user Scripts dir) like Setup-ReelForge.ps1 already did; install.sh checks brew and python3 and uses PEP 668-safe pip (plain pip3 fails on Homebrew Python). QA hook falls back python3 -> python (python3 is often a Microsoft Store stub on Windows). FLOW.md no longer tells Codex users to run the Claude-only /doctor; CLAUDE.md doc-path rule updated to forward slashes. Consistency guard for installers/hook. Dashboard v29, 67 tests.

## 6.4.5
- Audit loop: dashboard command builder and pipeline steps emitted Windows backslash paths while section 03 promised the sequence for PowerShell or the Mac terminal (backslash is a literal filename character on macOS); now forward slashes, valid in both shells. FAQ no longer lists the shipped caption gallery (section 06b) as an open issue — only the community gallery remains. Consistency guard for builder paths. Dashboard v28, 66 tests.

## 6.4.4
- Audit loop: slash commands fixed to the real CLI (/distribute pointed at a nonexistent subcommand; /captions listed 3 of 6 styles; /edit-video missed portrait; /doctor gave only the Windows FFmpeg fix), CLAUDE.md/CONTRIBUTING/bug template Windows+Mac, README Mac quick start + six caption styles, README.pt-BR flow moved before the license with truncated sentence fixed, dashboard v27 sections 12/13 in PT-BR, EN-toggle keys repaired, and the Trusted Publishing auto-release claim removed (no publish workflow in the repo; PyPI lag stated honestly). 65 tests.

## 6.4.3
- Audit loop: ROADMAP/COMPARISON/BRAINSTORM no longer list shipped features (tracking, retakes, mix, MCP, PyPI) as future; ARCHITECTURE/STUDIO refreshed to the full layer stack; pyproject/PyPI metadata now Claude Code + Codex Desktop (Windows and Mac) with macOS classifier; CI matrix gains macos-latest; dashboard v26 section order 12/13/14, README.pt-BR hero + install section; consistency guard for shipped-vs-roadmap/metadata/CI. 64 tests.

## 6.4.2
- Audit loop: README.pt-BR test count 58 -> 63, dashboard PyPI stat corrected (PyPI serves 6.4.0, repo 6.4.2), stale README native/layout bullets refreshed, consistency guard for false PyPI claims. Dashboard v25.

## 6.4.1
- Dashboard v22: v4.5/v3.0 titles updated to v6.4; README cinema heading de-versioned.

## 6.4.0
- Self-audit gaps: dashboard v21 nav links to ecosystem/flow, FLOW/WORKFLOWS linked from AGENTS.md and CLAUDE.md, README.pt-BR complete flow, install.sh for macOS.

## 6.3.0
- Complete user flow explained everywhere: docs/FLOW.md (install -> ecosystem choice -> 3 modes step by step -> QA loop -> delivery), README flow section, dashboard v20 section 14.

## 6.2.0
- Loop audit: consistency test suite (counts/version/no-stale/Codex on every surface, 62 tests), docs/WORKFLOWS.md (dynamic workflows, subagent fan-out, loop engineering, connectors/MCP/plugins), build artifacts removed.

## 6.1.1
- Second full-surface sweep: corrected stale counts/status left in README and README.pt-BR (v1.0.0/35 tests/Windows-only -> v6.1.1/58 tests/Windows+Mac) (MCP 9 tools, honest status v6.1.1, 58 tests), CLAUDE.md (15 commands/6 skills/6 agents, MCP 9), ECOSYSTEM.md, plugin/marketplace manifests (MCP 9), dashboard v19 cards/meta/FAQ (6 skills/6 agents, Windows+Mac), CLI description and benchmark label (Claude Code + Codex, Windows and Mac).

## 6.1.0
- Full-surface audit: README/CLAUDE/docs/dashboard aligned to v6 (3 modes, ecosystem, Codex, 15/6/6 counts), dashboard v18 with ecosystem section, MCP 9th tool reelforge_ecosystem.

## 6.0.0
- 3-mode onboarding (reference+narration+voice clone / edit-with-reference / from scratch), companion ecosystem catalog with licenses and consent-gated installs, Codex Desktop support (AGENTS.md + .codex MCP config), 15 commands, 6 skills, 6 agents, orchestrator + QA loop engineering, docs/ECOSYSTEM.md.

## 5.1.0
- Exhaustive plugin hardening: PostToolUse QA hook after renders, allowed-tools on all 12 commands, tools on all 3 agents, plugin manifest tests, README install-inside-Claude-Code-Desktop section (Windows + Mac).

## 5.0.0
- Claude Code Desktop plugin complete (Windows + Mac): plugin.json v5.0.0, marketplace.json, 12 slash commands, 4 skills, 3 agents, MCP server with 8 tools (cinema templates + plan added). CLAUDE.md refreshed.

## 4.5.2
- Dashboard v16 visual fix: caption gallery burned-in background text no longer collides (strong overlay + title pill); simulator phone rebuilt (cinematic gradient scene, presenter silhouette, caption fully above safe zone); responsive breakpoints for phone/tablet/desktop, grids can no longer overflow small screens.

## 4.5.1
- Audit fix: dashboard sections 03/04/11 refreshed to v4.5 (builder now emits cinema/tracking/retakes/mix/approval/qa/cover/seo with verified flags; studio grid gained cinema/tracking/mix/MCP cards); CLI cinema help corrected 12 -> 52 templates.

## 4.5.0
- Cinema batch 6 (final reference batch): 8 new templates (file-rain, invoice-card, orbit-avatars, emoji-rain-free, fear-greed, coin-stacks, meditate-glow, neon-shapes-kinetic) — 52 total.
- Dashboard v14: 28 live cinema demos.

## 4.4.0
- Cinema batch 5: 8 new templates (mono-collage-story, graph-paper-logos, red-platform-worth, ladder-adapt, noir-search-cta, grid-posts, followers-crowd, growth-card) — 44 total.
- Dashboard v13: 24 live cinema demos.

## 4.3.0
- Cinema batch 4: 8 new templates (neon-evolution, clock-spiral, puzzle-focus, brick-build, retro-progress, cutting-mat-flatlay, field-question, serif-kinetic) — 36 total.
- Dashboard v12: 20 live cinema demos.

## 4.2.0
- Cinema batch 3: 8 new templates (timeline-cost, shield-3d-reveal, pixel-dissolve-intro, score-gauge, glow-kinetic-dark, hud-lesson, code-to-motion, form-stamp) — 28 total.
- Dashboard v11: 16 live cinema demos.

## 4.1.0
- Cinema: 8 new templates from reference batch 2 (kinetic-manifesto, chat-to-calendar, glass-orb-logo, cursor-click-cta, orbit-rings-growth, gallery-flythrough, type-wall, playlist-phone) — 20 total.
- Dashboard v10: 12 live cinema demos.

## 4.0.0
- Cinema engine: 12 product-film scene templates with easing/camera/palette DSL, HTML player and FFmpeg render (`reelforge cinema`).
- Dashboard v9: premium live cinema demos.
- 56 tests.


## 3.0.0 — 2026-12-16 (Styles + MCP + QA + Timeline Export)

- 24 one-command editing styles (caption + grade + cadence + sound)
- Approval sheet (frame at every cut) and self-check QA verdict
- Timeline export: CMX3600 EDL + FCPXML (Premiere/DaVinci)
- Cover typography generator and distribution SEO pack
- MCP server over stdio (6 tools), Claude plugin manifest, .mcp.json
- Windows install.ps1 (winget + pip, no admin)
- Dashboard: all 768 scene previews playable live, caption-style
  gallery with real pipeline frames, 20-item benchmark with 8 projects
- Benchmark refreshed with a wide 2026-12-16 sweep (OpenFilm,
  ghost-editor, Pireel added; stars updated)
- 50 unit tests passing

## 2.0.0 — 2026-12-16 (Tracking + Scene Library)

- Face tracking: detection smoothing, auto-reframe crop paths, callout
  anchors, optional local OpenCV detection (boxes only)
- Retake detection applied to the EDL (keep the clean last take)
- Music/SFX mix: sidechain ducking, studio cue placement, synthesized SFX
- Scene library: 768 original scene prompts (12x8x8) with executable
  canvas previews; 868 counted prompts/scenes with the curated bank
- Public benchmark: feature checklist vs adoption, kept separate
- Dashboard: scene gallery with search/copy + benchmark table
- 44 unit tests; tracked-crop and ducked-mix render smokes verified

## 1.0.0 — 2026-12-16 (Studio)

- Studio planner: transcript -> storyboard JSON with scene jobs, cues, QA
- Motion graphics ASS: lower-third, counter, chart, callout, progress
- Kinetic typography: impact, cascade, orbit, minimal styles
- B-roll engine: catalog + sidecar metadata, semantic matching,
  license manifest, PiP/fullscreen/split FFmpeg compositing
- Voice-clone studio: consent manifest, WAV QA, provider plans
  (XTTS, F5-TTS, OpenVoice, ElevenLabs), disclosure text
- 3D: Three.js hero scenes, Blender Cycles scripts, shot lists
- Prompt OS: 100 briefs in 17 categories + prompts-export
- Render: repeatable --overlay-ass layer stacking
- 35 unit tests; studio render smoke verified end to end

## 0.2.0 — 2026-12-16

- Prompt bank: 34 copy-paste briefs in 9 categories
  (`reelforge prompts list|show|search`, `docs/PROMPT-BANK.md`)
- `reelforge analyze` editorial analytics (WPM, pauses, fillers, hook)
- `reelforge transcribe` local faster-whisper adapter (optional extra)
- `reelforge preview` frames with platform safe-zone overlay
- `reelforge title` title/subtitle/lower-third ASS cards,
  `render --title-file`
- Punch-in zooms per EDL segment (`plan --punch-in`)
- Caption styles neon-cyan, minimal-mono and karaoke-box (six total)
- `reelforge batch` whole-folder renders
- Interactive futuristic dashboard on GitHub Pages (`docs/index.html`):
  pipeline map, caption simulator, command builder, prompt search
- Hero/pipeline SVG artwork, honest competitor comparison and a
  public brainstorm/roadmap
- 20 unit tests

## 0.1.0 — 2026-12-16

First public release.

- `reelforge doctor`, `init`, `probe`, `extract-audio`, `plan`,
  `captions` and `render` commands
- Pause removal from word timings with a reviewable JSON EDL
- Word-highlighted ASS captions (three styles) remapped onto the
  edited timeline, plus SRT export
- Reels/TikTok/Shorts/YouTube/square/portrait presets with cover,
  contain and blur-fill framing, loudness normalization and an
  optional progress bar
- Claude Code integration: `CLAUDE.md`, `video-editing` skill and
  `/edit-video`, `/captions`, `/doctor` slash commands
- Windows PowerShell setup (winget) and example render scripts
- Unit tests and CI on Windows and Ubuntu, including a real FFmpeg
  render smoke test
