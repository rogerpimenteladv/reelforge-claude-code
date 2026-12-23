#!/bin/sh
set +x +v
# Limit: an inherited xtrace + PS4='$(...)' expands while
# tracing the line above, before set +x can run; the doctor
# one-liner drops PS4/SHELLOPTS via env -u before invoking us.
# ReelForge setup for macOS (Claude Code Desktop / Codex Desktop)
set -e
# Inherited shell state must not break or redirect this installer:
# SHELLOPTS=nounset would kill unguarded $VIRTUAL_ENV/$HOME reads,
# CDPATH makes `cd` print the directory (corrupting abs_path
# capture), and a non-default IFS breaks word splitting below.
set +u
unset CDPATH
IFS=' 
'
# Drop relative/empty PATH entries before resolving ANYTHING by
# bare name -- including the uname check below: with PATH=.:... a
# planted ./uname (or ./python3.12, ./ffmpeg) in the download
# directory would execute before any validation. Builtins only.
_clean_path=""; _old_ifs="$IFS"; IFS=:
set -f
for _p in $PATH; do
  case "$_p" in
    /*) _clean_path="${_clean_path:+$_clean_path:}$_p" ;;
  esac
done
set +f
IFS="$_old_ifs"; PATH="$_clean_path"; export PATH
unset _clean_path _old_ifs _p
# macOS only: on Linux this would pip --break-system-packages
# into the distro Python (PEP 668 exists to stop exactly that).
if [ "$(uname -s)" != "Darwin" ]; then
  echo "install.sh is the macOS installer; on Windows use install.ps1, on Linux use pip install reelforge-claude-code in a venv." >&2
  exit 1
fi
# Safe-path for EVERY Python this installer runs (probes, pip,
# ensurepip, the installed reelforge entry point): without it a
# module in the current directory (pip.py, site.py, json.py...)
# hijacks the interpreter. PYTHONSAFEPATH=1 is the env form of
# `python -P` (3.11+; older interpreters ignore it and are then
# rejected by the version probes). Exported only inside this
# installer process, never in the user's shell.
export PYTHONSAFEPATH=1
# Inherited variables that silently redirect/break the install:
# PYTHONUSERBASE moves the user site (reelforge lands where the
# persisted PATH does not point); PIP_CONSTRAINT /
# PIP_BUILD_CONSTRAINT / PIP_REQUIRE_HASHES / PIP_ONLY_BINARY /
# PIP_NO_BINARY / PIP_PREFER_BINARY / PIP_NO_BUILD_ISOLATION can
# make the pinned install fail or build differently. Warn (values
# redacted) and clear them for this installer process only.
# PIP_NO_DEPS / PIP_REQUIRE_VIRTUALENV / PIP_USER / PIP_TARGET /
# PIP_PREFIX / PIP_ROOT / PYTHONNOUSERSITE / PYTHONHOME / PYTHONPATH
# silently break or redirect the install too (no-deps installs, a
# forced --user/target/prefix/root, a disabled user site, a foreign
# stdlib/module path): warn (redacted) and clear them below, for
# this installer process only -- never silently.
# CC/CFLAGS/LDFLAGS/ARCHFLAGS/CL/LINK/INCLUDE/LIB/TMPDIR/TEMP/TMP
# steer any sdist build pip falls back to (compiler, flags,
# include/lib paths, unpack dir): warn and clear likewise.
# PIP_INDEX_URL / PIP_EXTRA_INDEX_URL / PIP_CONFIG_FILE /
# PIP_FIND_LINKS / PIP_TRUSTED_HOST / PIP_PROXY are warn-only: a
# deliberate corporate mirror/proxy is legitimate and may be the
# only route to an index.
for pip_var in PIP_NO_DEPS PIP_REQUIRE_VIRTUALENV PIP_USER PIP_TARGET PIP_PREFIX PIP_ROOT PYTHONNOUSERSITE PYTHONHOME PYTHONPATH PIP_INDEX_URL PIP_EXTRA_INDEX_URL PIP_CONFIG_FILE PIP_FIND_LINKS PIP_TRUSTED_HOST PIP_PROXY PIP_CERT PIP_CLIENT_CERT PIP_CONSTRAINT PIP_BUILD_CONSTRAINT PIP_REQUIRE_HASHES PIP_ONLY_BINARY PIP_NO_BINARY PIP_PREFER_BINARY PIP_NO_BUILD_ISOLATION PYTHONUSERBASE PYTHONINSPECT PYTHONVERBOSE PYTHONPROFILEIMPORTTIME PYTHONOPTIMIZE PYTHONDEBUG PYTHONHASHSEED PYTHONIOENCODING PYTHONUTF8 PYTHONMALLOC PYTHONWARNINGS PY_PYTHON PY_PYTHON3 PIP_EXISTS_ACTION PIP_NO_COMPILE PYTHONPYCACHEPREFIX PYTHONDEVMODE PYTHONBREAKPOINT PYTHONLEGACYWINDOWSFSENCODING PYTHONLEGACYWINDOWSSTDIO PYTHONCOERCECLOCALE HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy SSL_CERT_FILE SSL_CERT_DIR REQUESTS_CA_BUNDLE CURL_CA_BUNDLE PIP_CACHE_DIR PIP_NO_INDEX PIP_LOG PIP_REQUIREMENT PIP_EDITABLE PIP_CONFIG_SETTINGS PIP_SRC PIP_REPORT PIP_DRY_RUN PIP_PRE PIP_PYTHON PIP_PLATFORM PIP_ABI PIP_IMPLEMENTATION PIP_PYTHON_VERSION PIP_IGNORE_REQUIRES_PYTHON PIP_FORCE_REINSTALL PIP_IGNORE_INSTALLED PIP_UPGRADE PIP_UPGRADE_STRATEGY PIP_BREAK_SYSTEM_PACKAGES PIP_GLOBAL_OPTION PIP_INSTALL_OPTION PIP_KEYRING_PROVIDER PIP_VERBOSE PIP_QUIET PIP_TIMEOUT PIP_RETRIES PIP_NO_CACHE_DIR PIP_ROOT_USER_ACTION PIP_USE_FEATURE PIP_USE_DEPRECATED PIP_CHECK_BUILD_DEPENDENCIES PIP_HASH PIP_NO_INPUT PIP_ISOLATED PIP_NO_CLEAN PIP_COMPILE PIP_NO_WARN_CONFLICTS PIP_NO_WARN_SCRIPT_LOCATION PIP_PROGRESS_BAR PIP_DEBUG PIP_USE_PEP517 PIP_DISABLE_PIP_VERSION_CHECK PIP_NO_COLOR PIP_NO_PYTHON_VERSION_WARNING OPENSSL_CONF OPENSSL_MODULES SSLKEYLOGFILE PYTHON_KEYRING_BACKEND CC CFLAGS LDFLAGS ARCHFLAGS CL LINK INCLUDE LIB TMPDIR TEMP TMP CXX CPPFLAGS AR LD RANLIB STRIP RUSTC RUSTC_WRAPPER RUSTFLAGS SDKROOT DEVELOPER_DIR MACOSX_DEPLOYMENT_TARGET; do
  eval "pip_val=\${$pip_var:-}"
  if [ -n "$pip_val" ]; then
    echo "WARNING: $pip_var is set in your environment: $(printf '%s' "$pip_val" | tr '\011\012\015' ' ' | tr -d '\000-\010\013-\037\177' | tr "'" '"' | sed 's#\([cC][oO][oO][kK][iI][eE][sS]\{0,1\}[[:space:]]*:[[:space:]]*\).*#\1***#g;s#\([tT][oO][kK][eE][nN][A-Za-z0-9_-]*[[:space:]]*[:=][[:space:]]*\"\)[^\"]*\"#\1***\"#g;s#\([pP][aA][sS][sS][wW][oO][rR][dD][A-Za-z0-9_-]*[[:space:]]*[:=][[:space:]]*\"\)[^\"]*\"#\1***\"#g;s#\([sS][eE][cC][rR][eE][tT][A-Za-z0-9_-]*[[:space:]]*[:=][[:space:]]*\"\)[^\"]*\"#\1***\"#g;s#\([pP][aA][sS][sS][wW][dD][A-Za-z0-9_-]*[[:space:]]*[:=][[:space:]]*\"\)[^\"]*\"#\1***\"#g' | sed 's#://[^[:space:]]*@\([^[:space:]/]*\)#://***@\1#g;s#\([bB][eE][aA][rR][eE][rR]\)[[:space:]]\{1,\}[^[:space:]]*#\1 ***#g;s#\([bB][aA][sS][iI][cC]\)[[:space:]]\{1,\}[^[:space:]]*#\1 ***#g;s#\([tT][oO][kK][eE][nN]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([tT][oO][kK][eE][nN][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][oO][rR][dD]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][oO][rR][dD][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][cC][rR][eE][tT]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][cC][rR][eE][tT][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([cC][lL][iI][eE][nN][tT][_-][sS][eE][cC][rR][eE][tT]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([cC][lL][iI][eE][nN][tT][_-][sS][eE][cC][rR][eE][tT][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([aA][uU][tT][hH][oO][rR][iI][zZ][aA][tT][iI][oO][nN]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([aA][uU][tT][hH][oO][rR][iI][zZ][aA][tT][iI][oO][nN][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([xX]-[aA][pP][iI]-[kK][eE][yY]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([xX]-[aA][pP][iI]-[kK][eE][yY][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([aA][pP][iI][-_][kK][eE][yY]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([aA][pP][iI][-_][kK][eE][yY][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][dD]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][dD][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([pP][wW][dD]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][wW][dD][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([aA][pP][iI][kK][eE][yY]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g' | sed 's#://[^[:space:]]*@\([^[:space:]/]*\)#://***@\1#g;s#\([aA][pP][iI][kK][eE][yY][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([aA][uU][tT][hH]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([aA][uU][tT][hH][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([cC][rR][eE][dD][eE][nN][tT][iI][aA][lL][sS]\{0,1\}"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([cC][rR][eE][dD][eE][nN][tT][iI][aA][lL][sS]\{0,1\}[[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([cC][oO][oO][kK][iI][eE][sS]\{0,1\}"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([cC][oO][oO][kK][iI][eE][sS]\{0,1\}[[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][sS][sS][iI][oO][nN]\([iI][dD]\)\{0,1\}"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][sS][sS][iI][oO][nN]\([iI][dD]\)\{0,1\}[[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([rR][eE][sS][pP][oO][nN][sS][eE]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([rR][eE][sS][pP][oO][nN][sS][eE][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([pP][rR][iI][vV][aA][tT][eE][_-][kK][eE][yY]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][rR][iI][vV][aA][tT][eE][_-][kK][eE][yY][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([tT][oO][kK][eE][nN][A-Za-z0-9_-]*"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][oO][rR][dD][A-Za-z0-9_-]*"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][cC][rR][eE][tT][A-Za-z0-9_-]*"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][dD][A-Za-z0-9_-]*"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([^:/]\)/tok[^[:space:]/]*#\1/***#g;s#\([^:/]\)/[^[:space:]/]*[_-]tok[^[:space:]/]*#\1/***#g;s#\([^:/]\)/[^[:space:]/]\{8,\}#\1/***#g;s#[^[:space:]:/][^[:space:]:]*:[^[:space:]@/][^[:space:]@]*@\([^[:space:]/]*\)#***@\1#g;s#\([?#]\)[^[:space:]]*#\1***#g')"
    case "$pip_var" in
      PIP_INDEX_URL|PIP_EXTRA_INDEX_URL|PIP_CONFIG_FILE|PIP_FIND_LINKS|PIP_TRUSTED_HOST|PIP_PROXY|PIP_CERT|PIP_CLIENT_CERT|HTTP_PROXY|HTTPS_PROXY|ALL_PROXY|http_proxy|https_proxy|all_proxy|SSL_CERT_FILE|SSL_CERT_DIR|REQUESTS_CA_BUNDLE|CURL_CA_BUNDLE|PIP_CACHE_DIR)
        echo "pip will use that index/config/proxy instead of plain PyPI for this install; if the install fails or installs an unexpected build, unset it and rerun." ;;
      *)
        echo "It is cleared for this install only (your shell is unchanged); if you need it, the manual pip command printed later must be adjusted by you." ;;
    esac
  fi
done
# PYTHONINSPECT would drop probes into a REPL and hang the
# installer; PYTHONVERBOSE/PROFILEIMPORTTIME pollute probe output;
# PIP_EXISTS_ACTION=ignore keeps stale files under a pip "success".
# Invalid PYTHONHASHSEED/PYTHONIOENCODING/PYTHONUTF8/PYTHONMALLOC
# kill every Python at startup (probes would report "no Python"
# even after a fresh install); PYTHONWARNINGS=error turns
# pip/dependency warnings into install errors.
unset PIP_NO_DEPS PIP_REQUIRE_VIRTUALENV PIP_USER PIP_TARGET \
  PIP_PREFIX PIP_ROOT PYTHONNOUSERSITE PYTHONHOME PYTHONPATH \
  PYTHONUSERBASE PIP_CONSTRAINT PIP_BUILD_CONSTRAINT \
  PIP_REQUIRE_HASHES PIP_ONLY_BINARY PIP_NO_BINARY \
  PIP_PREFER_BINARY PIP_NO_BUILD_ISOLATION \
  PYTHONINSPECT PYTHONVERBOSE PYTHONPROFILEIMPORTTIME \
  PYTHONOPTIMIZE PYTHONDEBUG PYTHONHASHSEED PYTHONIOENCODING \
  PYTHONUTF8 PYTHONMALLOC PYTHONWARNINGS PY_PYTHON PY_PYTHON3 \
  PIP_EXISTS_ACTION PIP_NO_COMPILE PIP_NO_INDEX PIP_LOG \
  PIP_REQUIREMENT PIP_EDITABLE PIP_CONFIG_SETTINGS PIP_SRC \
  PIP_REPORT PIP_DRY_RUN PIP_PRE PIP_PYTHON PIP_PLATFORM PIP_ABI PIP_IMPLEMENTATION PIP_PYTHON_VERSION PIP_IGNORE_REQUIRES_PYTHON PIP_FORCE_REINSTALL PIP_IGNORE_INSTALLED PIP_UPGRADE PIP_UPGRADE_STRATEGY PIP_BREAK_SYSTEM_PACKAGES PIP_GLOBAL_OPTION PIP_INSTALL_OPTION PIP_KEYRING_PROVIDER PIP_VERBOSE PIP_QUIET PIP_TIMEOUT PIP_RETRIES PIP_NO_CACHE_DIR PIP_ROOT_USER_ACTION PIP_USE_FEATURE PIP_USE_DEPRECATED PIP_CHECK_BUILD_DEPENDENCIES PIP_HASH PIP_NO_INPUT PIP_ISOLATED PIP_NO_CLEAN PIP_COMPILE PIP_NO_WARN_CONFLICTS PIP_NO_WARN_SCRIPT_LOCATION PIP_PROGRESS_BAR PIP_DEBUG PIP_USE_PEP517 PIP_DISABLE_PIP_VERSION_CHECK PIP_NO_COLOR PIP_NO_PYTHON_VERSION_WARNING OPENSSL_CONF OPENSSL_MODULES SSLKEYLOGFILE PYTHON_KEYRING_BACKEND \
  PYTHONPYCACHEPREFIX PYTHONDEVMODE PYTHONBREAKPOINT PYTHONLEGACYWINDOWSFSENCODING PYTHONLEGACYWINDOWSSTDIO PYTHONCOERCECLOCALE \
  CC CFLAGS LDFLAGS ARCHFLAGS CL LINK INCLUDE LIB TMPDIR TEMP TMP CXX CPPFLAGS AR LD RANLIB STRIP RUSTC RUSTC_WRAPPER RUSTFLAGS SDKROOT DEVELOPER_DIR MACOSX_DEPLOYMENT_TARGET
# Homebrew variables that redirect execution or downloads:
# HOMEBREW_GIT_PATH / HOMEBREW_CURL_PATH / HOMEBREW_CURLRC choose
# the git/curl binaries (and curl config) brew runs, so they are
# warned about (redacted) and cleared for this installer only.
# The mirror/remote variables are warn-only: a deliberate mirror
# is legitimate and may be the only route to bottles/formulae.
for brew_var in HOMEBREW_PREFIX HOMEBREW_CELLAR HOMEBREW_REPOSITORY HOMEBREW_TEMP HOMEBREW_CACHE HOMEBREW_LOGS HOMEBREW_EDITOR HOMEBREW_BROWSER HOMEBREW_FORCE_BREWED_GIT HOMEBREW_FORCE_BREWED_CURL HOMEBREW_NO_AUTO_UPDATE HOMEBREW_GIT_PATH HOMEBREW_CURL_PATH HOMEBREW_CURLRC CURL_HOME FFREPORT RUBYOPT RUBYLIB GIT_TRACE GIT_TRACE_PACKET GIT_TRACE_CURL \
    HOMEBREW_API_DOMAIN HOMEBREW_BOTTLE_DOMAIN HOMEBREW_ARTIFACT_DOMAIN HOMEBREW_PIP_INDEX_URL \
    HOMEBREW_BREW_GIT_REMOTE HOMEBREW_CORE_GIT_REMOTE; do
  eval "brew_val=\${$brew_var:-}"
  if [ -n "$brew_val" ]; then
    echo "WARNING: $brew_var is set in your environment: $(printf '%s' "$brew_val" | tr '\011\012\015' ' ' | tr -d '\000-\010\013-\037\177' | tr "'" '"' | sed 's#\([cC][oO][oO][kK][iI][eE][sS]\{0,1\}[[:space:]]*:[[:space:]]*\).*#\1***#g;s#\([tT][oO][kK][eE][nN][A-Za-z0-9_-]*[[:space:]]*[:=][[:space:]]*\"\)[^\"]*\"#\1***\"#g;s#\([pP][aA][sS][sS][wW][oO][rR][dD][A-Za-z0-9_-]*[[:space:]]*[:=][[:space:]]*\"\)[^\"]*\"#\1***\"#g;s#\([sS][eE][cC][rR][eE][tT][A-Za-z0-9_-]*[[:space:]]*[:=][[:space:]]*\"\)[^\"]*\"#\1***\"#g;s#\([pP][aA][sS][sS][wW][dD][A-Za-z0-9_-]*[[:space:]]*[:=][[:space:]]*\"\)[^\"]*\"#\1***\"#g' | sed 's#://[^[:space:]]*@\([^[:space:]/]*\)#://***@\1#g;s#\([bB][eE][aA][rR][eE][rR]\)[[:space:]]\{1,\}[^[:space:]]*#\1 ***#g;s#\([bB][aA][sS][iI][cC]\)[[:space:]]\{1,\}[^[:space:]]*#\1 ***#g;s#\([tT][oO][kK][eE][nN]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([tT][oO][kK][eE][nN][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][oO][rR][dD]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][oO][rR][dD][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][cC][rR][eE][tT]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][cC][rR][eE][tT][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([cC][lL][iI][eE][nN][tT][_-][sS][eE][cC][rR][eE][tT]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([cC][lL][iI][eE][nN][tT][_-][sS][eE][cC][rR][eE][tT][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([aA][uU][tT][hH][oO][rR][iI][zZ][aA][tT][iI][oO][nN]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([aA][uU][tT][hH][oO][rR][iI][zZ][aA][tT][iI][oO][nN][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([xX]-[aA][pP][iI]-[kK][eE][yY]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([xX]-[aA][pP][iI]-[kK][eE][yY][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([aA][pP][iI][-_][kK][eE][yY]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([aA][pP][iI][-_][kK][eE][yY][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][dD]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][dD][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([pP][wW][dD]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][wW][dD][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([aA][pP][iI][kK][eE][yY]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g' | sed 's#://[^[:space:]]*@\([^[:space:]/]*\)#://***@\1#g;s#\([aA][pP][iI][kK][eE][yY][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([aA][uU][tT][hH]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([aA][uU][tT][hH][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([cC][rR][eE][dD][eE][nN][tT][iI][aA][lL][sS]\{0,1\}"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([cC][rR][eE][dD][eE][nN][tT][iI][aA][lL][sS]\{0,1\}[[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([cC][oO][oO][kK][iI][eE][sS]\{0,1\}"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([cC][oO][oO][kK][iI][eE][sS]\{0,1\}[[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][sS][sS][iI][oO][nN]\([iI][dD]\)\{0,1\}"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][sS][sS][iI][oO][nN]\([iI][dD]\)\{0,1\}[[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([rR][eE][sS][pP][oO][nN][sS][eE]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([rR][eE][sS][pP][oO][nN][sS][eE][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([pP][rR][iI][vV][aA][tT][eE][_-][kK][eE][yY]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][rR][iI][vV][aA][tT][eE][_-][kK][eE][yY][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([tT][oO][kK][eE][nN][A-Za-z0-9_-]*"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][oO][rR][dD][A-Za-z0-9_-]*"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][cC][rR][eE][tT][A-Za-z0-9_-]*"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][dD][A-Za-z0-9_-]*"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([^:/]\)/tok[^[:space:]/]*#\1/***#g;s#\([^:/]\)/[^[:space:]/]*[_-]tok[^[:space:]/]*#\1/***#g;s#\([^:/]\)/[^[:space:]/]\{8,\}#\1/***#g;s#[^[:space:]:/][^[:space:]:]*:[^[:space:]@/][^[:space:]@]*@\([^[:space:]/]*\)#***@\1#g;s#\([?#]\)[^[:space:]]*#\1***#g')"
    case "$brew_var" in
      HOMEBREW_PREFIX|HOMEBREW_CELLAR|HOMEBREW_REPOSITORY|HOMEBREW_TEMP|HOMEBREW_CACHE|HOMEBREW_LOGS|HOMEBREW_EDITOR|HOMEBREW_BROWSER|HOMEBREW_FORCE_BREWED_GIT|HOMEBREW_FORCE_BREWED_CURL|HOMEBREW_NO_AUTO_UPDATE|HOMEBREW_GIT_PATH|HOMEBREW_CURL_PATH|HOMEBREW_CURLRC|CURL_HOME|FFREPORT|RUBYOPT|RUBYLIB|GIT_TRACE|GIT_TRACE_PACKET|GIT_TRACE_CURL)
        echo "It is cleared for this install only (your shell is unchanged), so brew runs its own git/curl." ;;
      *)
        echo "brew will use that mirror/remote instead of the default Homebrew one for this install; if the install fails or fetches an unexpected build, unset it and rerun." ;;
    esac
  fi
done
unset HOMEBREW_PREFIX HOMEBREW_CELLAR HOMEBREW_REPOSITORY HOMEBREW_TEMP HOMEBREW_CACHE HOMEBREW_LOGS HOMEBREW_EDITOR HOMEBREW_BROWSER HOMEBREW_FORCE_BREWED_GIT HOMEBREW_FORCE_BREWED_CURL HOMEBREW_NO_AUTO_UPDATE HOMEBREW_GIT_PATH HOMEBREW_CURL_PATH HOMEBREW_CURLRC CURL_HOME FFREPORT RUBYOPT RUBYLIB GIT_TRACE GIT_TRACE_PACKET GIT_TRACE_CURL
# GIT_* variables redirect the git brew runs (GIT_EXEC_PATH picks
# helper binaries, GIT_SSH_COMMAND/GIT_ASKPASS run commands,
# GIT_CONFIG_COUNT/KEY_n/VALUE_n inject config such as
# core.sshCommand or credential.helper, GIT_DIR/GIT_WORK_TREE/
# GIT_TEMPLATE_DIR/GIT_SSL_CAINFO move the repo/trust anchor):
# warn (redacted) and clear them for this installer only.
# DYLD_* library injection is honored by Homebrew binaries (SIP
# only strips it for system binaries): warn and clear likewise.
for git_var in GIT_TRACE2 GIT_TRACE2_EVENT GIT_TRACE2_PERF GIT_TRACE2_CONFIG_PARAMS GIT_PAGER PAGER GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_INDEX_FILE GIT_COMMON_DIR GIT_CONFIG_NOSYSTEM GIT_SSL_NO_VERIFY GIT_ALLOW_PROTOCOL GIT_EXEC_PATH GIT_SSH_COMMAND GIT_SSH GIT_ASKPASS \
    GIT_CONFIG_COUNT GIT_CONFIG_GLOBAL GIT_CONFIG_SYSTEM \
    GIT_CONFIG_PARAMETERS GIT_PROXY_COMMAND GIT_DIR GIT_WORK_TREE \
    GIT_TEMPLATE_DIR GIT_SSL_CAINFO DYLD_INSERT_LIBRARIES \
    DYLD_LIBRARY_PATH DYLD_FALLBACK_LIBRARY_PATH \
    DYLD_FRAMEWORK_PATH DYLD_FALLBACK_FRAMEWORK_PATH \
    LD_PRELOAD; do
  eval "git_val=\${$git_var:-}"
  if [ -n "$git_val" ]; then
    echo "WARNING: $git_var is set in your environment: $(printf '%s' "$git_val" | tr '\011\012\015' ' ' | tr -d '\000-\010\013-\037\177' | tr "'" '"' | sed 's#\([cC][oO][oO][kK][iI][eE][sS]\{0,1\}[[:space:]]*:[[:space:]]*\).*#\1***#g;s#\([tT][oO][kK][eE][nN][A-Za-z0-9_-]*[[:space:]]*[:=][[:space:]]*\"\)[^\"]*\"#\1***\"#g;s#\([pP][aA][sS][sS][wW][oO][rR][dD][A-Za-z0-9_-]*[[:space:]]*[:=][[:space:]]*\"\)[^\"]*\"#\1***\"#g;s#\([sS][eE][cC][rR][eE][tT][A-Za-z0-9_-]*[[:space:]]*[:=][[:space:]]*\"\)[^\"]*\"#\1***\"#g;s#\([pP][aA][sS][sS][wW][dD][A-Za-z0-9_-]*[[:space:]]*[:=][[:space:]]*\"\)[^\"]*\"#\1***\"#g' | sed 's#://[^[:space:]]*@\([^[:space:]/]*\)#://***@\1#g;s#\([bB][eE][aA][rR][eE][rR]\)[[:space:]]\{1,\}[^[:space:]]*#\1 ***#g;s#\([bB][aA][sS][iI][cC]\)[[:space:]]\{1,\}[^[:space:]]*#\1 ***#g;s#\([tT][oO][kK][eE][nN]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([tT][oO][kK][eE][nN][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][oO][rR][dD]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][oO][rR][dD][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][cC][rR][eE][tT]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][cC][rR][eE][tT][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([cC][lL][iI][eE][nN][tT][_-][sS][eE][cC][rR][eE][tT]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([cC][lL][iI][eE][nN][tT][_-][sS][eE][cC][rR][eE][tT][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([aA][uU][tT][hH][oO][rR][iI][zZ][aA][tT][iI][oO][nN]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([aA][uU][tT][hH][oO][rR][iI][zZ][aA][tT][iI][oO][nN][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([xX]-[aA][pP][iI]-[kK][eE][yY]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([xX]-[aA][pP][iI]-[kK][eE][yY][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([aA][pP][iI][-_][kK][eE][yY]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([aA][pP][iI][-_][kK][eE][yY][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][dD]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][dD][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([pP][wW][dD]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][wW][dD][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([aA][pP][iI][kK][eE][yY]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g' | sed 's#://[^[:space:]]*@\([^[:space:]/]*\)#://***@\1#g;s#\([aA][pP][iI][kK][eE][yY][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([aA][uU][tT][hH]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([aA][uU][tT][hH][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([cC][rR][eE][dD][eE][nN][tT][iI][aA][lL][sS]\{0,1\}"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([cC][rR][eE][dD][eE][nN][tT][iI][aA][lL][sS]\{0,1\}[[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([cC][oO][oO][kK][iI][eE][sS]\{0,1\}"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([cC][oO][oO][kK][iI][eE][sS]\{0,1\}[[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][sS][sS][iI][oO][nN]\([iI][dD]\)\{0,1\}"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][sS][sS][iI][oO][nN]\([iI][dD]\)\{0,1\}[[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([rR][eE][sS][pP][oO][nN][sS][eE]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([rR][eE][sS][pP][oO][nN][sS][eE][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([pP][rR][iI][vV][aA][tT][eE][_-][kK][eE][yY]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][rR][iI][vV][aA][tT][eE][_-][kK][eE][yY][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([tT][oO][kK][eE][nN][A-Za-z0-9_-]*"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][oO][rR][dD][A-Za-z0-9_-]*"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][cC][rR][eE][tT][A-Za-z0-9_-]*"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][dD][A-Za-z0-9_-]*"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([^:/]\)/tok[^[:space:]/]*#\1/***#g;s#\([^:/]\)/[^[:space:]/]*[_-]tok[^[:space:]/]*#\1/***#g;s#\([^:/]\)/[^[:space:]/]\{8,\}#\1/***#g;s#[^[:space:]:/][^[:space:]:]*:[^[:space:]@/][^[:space:]@]*@\([^[:space:]/]*\)#***@\1#g;s#\([?#]\)[^[:space:]]*#\1***#g')"
    echo "It is cleared for this install only (your shell is unchanged)."
  fi
done
# GIT_CONFIG_KEY_n / GIT_CONFIG_VALUE_n pairs (n = 0..count-1):
# warn (redacted -- a value can carry a credential header) BEFORE
# unsetting each pair, like every other cleared variable above.
_git_n=0
while [ "$_git_n" -lt 64 ]; do
  for _git_pair in "GIT_CONFIG_KEY_$_git_n" "GIT_CONFIG_VALUE_$_git_n"; do
    eval "_git_pair_val=\${$_git_pair:-}"
    if [ -n "$_git_pair_val" ]; then
      echo "WARNING: $_git_pair is set in your environment: $(printf '%s' "$_git_pair_val" | tr '\011\012\015' ' ' | tr -d '\000-\010\013-\037\177' | tr "'" '"' | sed 's#\([cC][oO][oO][kK][iI][eE][sS]\{0,1\}[[:space:]]*:[[:space:]]*\).*#\1***#g;s#\([tT][oO][kK][eE][nN][A-Za-z0-9_-]*[[:space:]]*[:=][[:space:]]*\"\)[^\"]*\"#\1***\"#g;s#\([pP][aA][sS][sS][wW][oO][rR][dD][A-Za-z0-9_-]*[[:space:]]*[:=][[:space:]]*\"\)[^\"]*\"#\1***\"#g;s#\([sS][eE][cC][rR][eE][tT][A-Za-z0-9_-]*[[:space:]]*[:=][[:space:]]*\"\)[^\"]*\"#\1***\"#g;s#\([pP][aA][sS][sS][wW][dD][A-Za-z0-9_-]*[[:space:]]*[:=][[:space:]]*\"\)[^\"]*\"#\1***\"#g' | sed 's#://[^[:space:]]*@\([^[:space:]/]*\)#://***@\1#g;s#\([bB][eE][aA][rR][eE][rR]\)[[:space:]]\{1,\}[^[:space:]]*#\1 ***#g;s#\([bB][aA][sS][iI][cC]\)[[:space:]]\{1,\}[^[:space:]]*#\1 ***#g;s#\([tT][oO][kK][eE][nN]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([tT][oO][kK][eE][nN][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][oO][rR][dD]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][oO][rR][dD][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][cC][rR][eE][tT]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][cC][rR][eE][tT][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([cC][lL][iI][eE][nN][tT][_-][sS][eE][cC][rR][eE][tT]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([cC][lL][iI][eE][nN][tT][_-][sS][eE][cC][rR][eE][tT][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([aA][uU][tT][hH][oO][rR][iI][zZ][aA][tT][iI][oO][nN]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([aA][uU][tT][hH][oO][rR][iI][zZ][aA][tT][iI][oO][nN][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([xX]-[aA][pP][iI]-[kK][eE][yY]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([xX]-[aA][pP][iI]-[kK][eE][yY][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([aA][pP][iI][-_][kK][eE][yY]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([aA][pP][iI][-_][kK][eE][yY][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][dD]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][dD][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([pP][wW][dD]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][wW][dD][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([aA][pP][iI][kK][eE][yY]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g' | sed 's#://[^[:space:]]*@\([^[:space:]/]*\)#://***@\1#g;s#\([aA][pP][iI][kK][eE][yY][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([aA][uU][tT][hH]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([aA][uU][tT][hH][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([cC][rR][eE][dD][eE][nN][tT][iI][aA][lL][sS]\{0,1\}"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([cC][rR][eE][dD][eE][nN][tT][iI][aA][lL][sS]\{0,1\}[[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([cC][oO][oO][kK][iI][eE][sS]\{0,1\}"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([cC][oO][oO][kK][iI][eE][sS]\{0,1\}[[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][sS][sS][iI][oO][nN]\([iI][dD]\)\{0,1\}"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][sS][sS][iI][oO][nN]\([iI][dD]\)\{0,1\}[[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([rR][eE][sS][pP][oO][nN][sS][eE]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([rR][eE][sS][pP][oO][nN][sS][eE][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([pP][rR][iI][vV][aA][tT][eE][_-][kK][eE][yY]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][rR][iI][vV][aA][tT][eE][_-][kK][eE][yY][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([tT][oO][kK][eE][nN][A-Za-z0-9_-]*"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][oO][rR][dD][A-Za-z0-9_-]*"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][cC][rR][eE][tT][A-Za-z0-9_-]*"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][dD][A-Za-z0-9_-]*"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([^:/]\)/tok[^[:space:]/]*#\1/***#g;s#\([^:/]\)/[^[:space:]/]*[_-]tok[^[:space:]/]*#\1/***#g;s#\([^:/]\)/[^[:space:]/]\{8,\}#\1/***#g;s#[^[:space:]:/][^[:space:]:]*:[^[:space:]@/][^[:space:]@]*@\([^[:space:]/]*\)#***@\1#g;s#\([?#]\)[^[:space:]]*#\1***#g')"
      echo "It is cleared for this install only (your shell is unchanged)."
    fi
  done
  unset "GIT_CONFIG_KEY_$_git_n" "GIT_CONFIG_VALUE_$_git_n"
  _git_n=$((_git_n + 1))
done
unset _git_n _git_pair _git_pair_val git_var git_val
unset GIT_TRACE2 GIT_TRACE2_EVENT GIT_TRACE2_PERF GIT_TRACE2_CONFIG_PARAMS GIT_PAGER PAGER GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_INDEX_FILE GIT_COMMON_DIR GIT_CONFIG_NOSYSTEM GIT_SSL_NO_VERIFY GIT_ALLOW_PROTOCOL GIT_EXEC_PATH GIT_SSH_COMMAND GIT_SSH GIT_ASKPASS \
  GIT_CONFIG_COUNT GIT_CONFIG_GLOBAL GIT_CONFIG_SYSTEM \
  GIT_CONFIG_PARAMETERS GIT_PROXY_COMMAND GIT_DIR GIT_WORK_TREE \
  GIT_TEMPLATE_DIR GIT_SSL_CAINFO DYLD_INSERT_LIBRARIES \
  DYLD_LIBRARY_PATH DYLD_FALLBACK_LIBRARY_PATH \
  DYLD_FRAMEWORK_PATH DYLD_FALLBACK_FRAMEWORK_PATH LD_PRELOAD
# Canonicalize a relative executable path to absolute BEFORE it is
# persisted (profile shellenv line, MCP registration): a relative
# PY/BREW (relative PATH entry, relative VIRTUAL_ENV) would be
# re-resolved against whatever cwd a future shell/app starts in.
abs_path() {
  _ap="$1"
  case "$_ap" in
    /*) printf '%s' "$_ap"; return 0 ;;
    */*) ;;
    *) _ap="$(command -v "$_ap" 2>/dev/null || printf '%s' "$_ap")" ;;
  esac
  case "$_ap" in
    /*) printf '%s' "$_ap" ;;
    */*)
      _ap_dir="$(dirname "$_ap")"; _ap_base="$(basename "$_ap")"
      if [ -d "$_ap_dir" ]; then
        printf '%s/%s' "$(cd "$_ap_dir" && pwd)" "$_ap_base"
      else
        printf '%s' "$_ap"
      fi ;;
    *) printf '%s' "$_ap" ;;
  esac
}
# A clean Mac (or an app launched from Finder) often has Homebrew
# installed but NOT on PATH: probe the two standard prefixes and put
# the brew prefix on this session's PATH before checking anything.
BREW=""
BREW_BIN=""
# PATH as inherited, BEFORE find_brew prepends the brew prefix for
# this session (kept for diagnostics; brew persistence below keys on
# the exact shellenv line, not on inherited-PATH presence).
INHERITED_PATH="$PATH"
find_brew() {
  # Validate by execution: a broken Intel brew left on PATH after an
  # Apple Silicon migration must not shadow the working prefix brew.
  BREW=""; BREW_BIN=""
  # Native prefix first: an Intel brew earlier on PATH (Rosetta
  # terminal/migration) must not shadow the native one and install
  # x86_64 Python/FFmpeg on Apple Silicon.
  case "$(uname -m 2>/dev/null)" in
    arm64|aarch64) _brew_order="/opt/homebrew/bin/brew /usr/local/bin/brew" ;;
    *) _brew_order="/usr/local/bin/brew /opt/homebrew/bin/brew" ;;
  esac
  for cand in $_brew_order "$(command -v brew 2>/dev/null)"; do
    if [ -n "$cand" ] && [ -x "$cand" ] && "$cand" --version >/dev/null 2>&1; then
      BREW="$cand"; break
    fi
  done
  if [ -z "$BREW" ]; then
    return 0
  fi
  # A relative PATH entry can make command -v print a relative
  # brew; the shellenv line persisted below must be absolute.
  BREW="$(abs_path "$BREW")"
  BREW_BIN="$(dirname "$BREW")"
  # shellenv also exports HOMEBREW_PREFIX etc.; if it fails or prints
  # nothing, at least prepend the prefix's bin dir so brew-installed
  # tools resolve.
  shellenv_out="$("$BREW" shellenv 2>/dev/null)" || shellenv_out=""
  if [ -n "$shellenv_out" ]; then
    eval "$shellenv_out"
  else
    PATH="$(dirname "$BREW"):$PATH"
  fi
  export PATH
  hash -r 2>/dev/null || true
}
need_brew() {
  find_brew
  [ -n "$BREW" ] || {
    echo "Homebrew not found, and it is needed to install $1."
    echo "Install it from https://brew.sh (or install $1 manually), then rerun the installer (./install.sh, or the curl command from the README)"
    exit 1
  }
}
find_brew
# macOS ships /usr/bin/python3 (Command Line Tools, often 3.9): ReelForge
# needs 3.11+, so check the version, not just existence. Brew is only
# required for whatever is actually missing.
PY=""
if [ -n "$VIRTUAL_ENV" ]; then
  # An active venv wins over every other Python: pip must land in THAT
  # venv, never in a Homebrew/system Python found on PATH.
  if [ -x "$VIRTUAL_ENV/bin/python" ]; then PY="$VIRTUAL_ENV/bin/python"
  elif [ -x "$VIRTUAL_ENV/bin/python3" ]; then PY="$VIRTUAL_ENV/bin/python3"; fi
  if [ -z "$PY" ] || ! env -u PYTHONHOME -u PYTHONPATH "$PY" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
    echo "ERROR: a virtualenv is active ($VIRTUAL_ENV) but its python is missing or older than 3.11."
    echo "Run 'deactivate' and rerun the installer for a permanent user install, or activate a Python 3.11+ venv."
    exit 1
  fi
  echo "WARNING: a virtualenv is active ($VIRTUAL_ENV). ReelForge will install"
  echo "into $PY and its bin/ will NOT be persisted to your shell profile; deactivate"
  echo "and rerun for a permanent user install."
  VENV_INSTALL=1
  venv_arch=$(env -u PYTHONHOME -u PYTHONPATH "$PY" -c 'import platform, struct; print("{0}|{1}".format(platform.machine(), struct.calcsize("P") * 8))' 2>/dev/null) || venv_arch=""
  venv_machine=$(printf '%s' "${venv_arch%%|*}" | tr '[:upper:]' '[:lower:]')
  case "$venv_machine" in amd64) venv_machine="x86_64" ;; aarch64) venv_machine="arm64" ;; esac
  host_arch_now="$(uname -m 2>/dev/null | tr '[:upper:]' '[:lower:]')"
  case "$host_arch_now" in amd64) host_arch_now="x86_64" ;; aarch64) host_arch_now="arm64" ;; esac
  if [ -n "$venv_machine" ] && [ -n "$host_arch_now" ] \
      && [ "$venv_machine" != "$host_arch_now" ]; then
    echo "WARNING: that venv Python is $venv_machine but this machine is $host_arch_now (emulation/Rosetta): pip will install $venv_machine wheels and native dependencies may mismatch. Prefer a native $host_arch_now Python 3.12/3.11."
    ARCH_MISMATCH="Python architecture $venv_machine does not match this machine ($host_arch_now): it runs via emulation and pip installed $venv_machine wheels; rerun with a native $host_arch_now Python 3.12/3.11."
  fi
else
  # Prefer 3.12/3.11 (the [transcribe] wheel range) over a newer default,
  # and a permanent Python over a venv one: a venv python3.12 on PATH
  # (VIRTUAL_ENV unset) used to win over a brew python3.11 and end
  # INCOMPLETE. Venv/Conda candidates are only a last resort. Probe the
  # ACTUAL version of every candidate and rank by it (3.12, then 3.11,
  # then the newest other, like install.ps1) instead of trusting name
  # order: a generic python3 that IS 3.12/3.11 used to lose to an
  # earlier python3.13/python3.14 and force the core-only fallback.
  # Ties keep the earlier candidate name.
  PY_FALLBACK=""
  PY_BEST_RANK=99; PY_BEST_VER=-1; PY_BEST_ARCH=99; PY_ARCH_DESC=""
  PY_FALLBACK_RANK=99; PY_FALLBACK_VER=-1; PY_FALLBACK_ARCH=99
  PY_FALLBACK_DESC=""
  # Host architecture: a Rosetta (x86_64) Python on Apple Silicon
  # runs, but pip then installs x86_64 wheels and native deps can
  # mismatch the arm64 ffmpeg. Rank a native-arch 64-bit candidate
  # first; unknown arch (probe printed none) counts as compatible.
  HOST_ARCH="$(uname -m 2>/dev/null | tr '[:upper:]' '[:lower:]')"
  case "$HOST_ARCH" in
    amd64) HOST_ARCH="x86_64" ;;
    aarch64) HOST_ARCH="arm64" ;;
  esac
  for cand in python3.12 python3.11 python3.13 python3.14 python3; do
    command -v "$cand" >/dev/null 2>&1 || continue
    cand_probe=$(env -u PYTHONHOME -u PYTHONPATH "$cand" -c 'import platform, struct, sys; print("{0}.{1}|{2}|{3}".format(sys.version_info.major, sys.version_info.minor, platform.machine(), struct.calcsize("P") * 8))' 2>/dev/null) || cand_probe=""
    cand_ver=${cand_probe%%|*}
    cand_rest=${cand_probe#*|}
    if [ "$cand_rest" = "$cand_probe" ]; then cand_rest=""; fi
    cand_machine=${cand_rest%%|*}
    cand_bits=${cand_rest#*|}
    if [ "$cand_bits" = "$cand_rest" ]; then cand_bits=""; fi
    cand_machine=$(printf '%s' "$cand_machine" | tr '[:upper:]' '[:lower:]')
    case "$cand_machine" in
      amd64) cand_machine="x86_64" ;;
      aarch64) cand_machine="arm64" ;;
    esac
    if [ -z "$cand_machine" ] || [ -z "$HOST_ARCH" ]; then
      cand_arch=0
    elif [ "$cand_machine" = "$HOST_ARCH" ] \
        && { [ -z "$cand_bits" ] || [ "$cand_bits" = "64" ]; }; then
      cand_arch=0
    else
      cand_arch=1
    fi
    cand_desc="$cand_machine/${cand_bits:-?}-bit"
    case "$cand_ver" in
      [0-9]*.[0-9]*) ;;
      *) continue ;;
    esac
    cand_major=${cand_ver%%.*}
    cand_minor=${cand_ver#*.}
    cand_minor=${cand_minor%%.*}
    case "$cand_major$cand_minor" in
      *[!0-9]*|"") continue ;;
    esac
    if [ "$cand_major" -lt 3 ] \
        || { [ "$cand_major" -eq 3 ] && [ "$cand_minor" -lt 11 ]; }; then
      continue
    fi
    if [ "$cand_ver" = "3.12" ]; then cand_rank=0
    elif [ "$cand_ver" = "3.11" ]; then cand_rank=1
    else cand_rank=2; fi
    cand_ver_num=$((cand_major * 1000 + cand_minor))
    # Permanent = neither venv nor Conda: a Conda python has
    # sys.prefix == sys.base_prefix yet lives in a deletable
    # environment (conda-meta under the prefix, or the prefix is
    # the active $CONDA_PREFIX), so it is only a last resort.
    if env -u PYTHONHOME -u PYTHONPATH "$cand" -c 'import os, sys; conda = os.path.isdir(os.path.join(sys.prefix, "conda-meta")) or (os.environ.get("CONDA_PREFIX") and os.path.normcase(os.path.abspath(sys.prefix)) == os.path.normcase(os.path.abspath(os.environ["CONDA_PREFIX"]))); raise SystemExit(0 if sys.prefix == sys.base_prefix and not conda else 1)' 2>/dev/null; then
      # Lexicographic: native arch first, then 3.12 > 3.11 > newest.
      if [ "$cand_arch" -lt "$PY_BEST_ARCH" ] \
          || { [ "$cand_arch" -eq "$PY_BEST_ARCH" ] \
               && { [ "$cand_rank" -lt "$PY_BEST_RANK" ] \
                    || { [ "$cand_rank" -eq "$PY_BEST_RANK" ] \
                         && [ "$cand_ver_num" -gt "$PY_BEST_VER" ]; }; }; }; then
        PY="$cand"; PY_BEST_RANK=$cand_rank; PY_BEST_VER=$cand_ver_num
        PY_BEST_ARCH=$cand_arch; PY_ARCH_DESC="$cand_desc"
      fi
    elif [ "$cand_arch" -lt "$PY_FALLBACK_ARCH" ] \
        || { [ "$cand_arch" -eq "$PY_FALLBACK_ARCH" ] \
             && { [ "$cand_rank" -lt "$PY_FALLBACK_RANK" ] \
                  || { [ "$cand_rank" -eq "$PY_FALLBACK_RANK" ] \
                       && [ "$cand_ver_num" -gt "$PY_FALLBACK_VER" ]; }; }; }; then
      # Fallback (venv/Conda) is ranked by arch+version too, not
      # first-found: a 3.13 venv must not beat a native 3.12 venv.
      PY_FALLBACK="$cand"
      PY_FALLBACK_RANK=$cand_rank; PY_FALLBACK_VER=$cand_ver_num
      PY_FALLBACK_ARCH=$cand_arch; PY_FALLBACK_DESC="$cand_desc"
    fi
  done
  [ -n "$PY" ] || PY="$PY_FALLBACK"
  if [ "$PY_BEST_ARCH" -eq 99 ] && [ -n "$PY_FALLBACK" ]; then
    PY_BEST_ARCH=$PY_FALLBACK_ARCH; PY_ARCH_DESC="$PY_FALLBACK_DESC"
  fi
  if [ -n "$PY" ] && [ "${PY_BEST_ARCH:-0}" -eq 1 ]; then
    echo "WARNING: the selected Python ($PY, $PY_ARCH_DESC) does not match this machine's architecture ($HOST_ARCH): it runs via emulation (Rosetta), pip will install $PY_ARCH_DESC wheels, and native dependencies may mismatch. Prefer a native $HOST_ARCH Python 3.12/3.11 and rerun."
    ARCH_MISMATCH="Python architecture $PY_ARCH_DESC does not match this machine ($HOST_ARCH): it runs via emulation and pip installed $PY_ARCH_DESC wheels; rerun with a native $HOST_ARCH Python 3.12/3.11."
  fi
fi
# Pin the validated interpreter to an absolute path NOW: later
# find_brew calls prepend the Homebrew prefix and a bare
# python3.12/python3 would re-resolve to a different, unvalidated
# interpreter (other version/PEP 668/venv) for pip and repairs.
if [ -n "$PY" ]; then
  # abs_path, not bare command -v: a relative VIRTUAL_ENV or a
  # relative PATH entry makes command -v print a relative path,
  # which must never be persisted (MCP registration, profile).
  PY="$(abs_path "$PY")"
fi
if [ -n "${PY_FALLBACK:-}" ]; then
  PY_FALLBACK="$(abs_path "$PY_FALLBACK")"
fi
# A venv can be on PATH without VIRTUAL_ENV set (activated in another
# shell, or python3.12 pointing into one): detect by prefix, not env var,
# or pip gets --break-system-packages inside the venv and its bin/ gets
# persisted to the shell profile as a ghost entry.
IN_VENV=""
if [ -n "$VIRTUAL_ENV" ]; then IN_VENV=1
elif [ -n "$PY" ] && env -u PYTHONHOME -u PYTHONPATH "$PY" -c 'import sys; raise SystemExit(0 if sys.prefix != sys.base_prefix else 1)' 2>/dev/null; then
  IN_VENV=1
  echo "WARNING: $PY is inside a virtualenv (VIRTUAL_ENV is not set). ReelForge"
  echo "will install into that venv and its bin/ will NOT be persisted to"
  echo "your shell profile; rerun with a non-venv Python for a permanent user install."
  VENV_INSTALL=1
elif [ -n "$PY" ] && env -u PYTHONHOME -u PYTHONPATH "$PY" -c 'import os, sys; conda = os.path.isdir(os.path.join(sys.prefix, "conda-meta")) or (os.environ.get("CONDA_PREFIX") and os.path.normcase(os.path.abspath(sys.prefix)) == os.path.normcase(os.path.abspath(os.environ["CONDA_PREFIX"]))); raise SystemExit(0 if conda else 1)' 2>/dev/null; then
  # Conda is not a permanent Python either: the environment can be
  # deleted/recreated, so treat it exactly like a venv (no persisted
  # PATH, INCOMPLETE) instead of persisting a ghost profile entry.
  IN_VENV=1
  echo "WARNING: $PY is a Conda Python (conda-meta under its prefix, or the"
  echo "active CONDA_PREFIX). ReelForge will install into that Conda"
  echo "environment and its bin/ will NOT be persisted to your shell"
  echo "profile; run 'conda deactivate' (outside any Conda environment)"
  echo "and rerun for a permanent user install."
  VENV_INSTALL=1
fi
INCOMPLETE=""
note_incomplete() { INCOMPLETE="${INCOMPLETE}
  - $1"; }
if [ -n "$PY" ]; then
  :
else
  need_brew "Python 3.11+"
  # Pin 3.12: it is the newest line the [transcribe] extra
  # (faster-whisper) reliably ships wheels for.
  "$BREW" install python@3.12 </dev/null || {
    echo "ERROR: 'brew install python@3.12' failed (see Homebrew output above)."
    echo "Fix Homebrew (brew doctor), or install Python 3.11+ manually, then rerun the installer."
    exit 1
  }
  find_brew
  PY="$("$BREW" --prefix python@3.12)/bin/python3.12"
  [ -x "$PY" ] || PY="$("$BREW" --prefix)/bin/python3"
  if [ ! -x "$PY" ] || ! env -u PYTHONHOME -u PYTHONPATH "$PY" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then
    echo "ERROR: brew installed python@3.12 but $PY is missing or older than 3.11."
    echo "Fix Homebrew (brew doctor), or install Python 3.11+ manually, then rerun the installer."
    exit 1
  fi
fi
ffmpeg_ok() {
  # Validate by execution, not existence: a wrong-arch/shim ffmpeg on
  # PATH must trigger the brew install, not a late doctor failure.
  command -v ffmpeg >/dev/null && ffmpeg -version >/dev/null 2>&1 \
    && command -v ffprobe >/dev/null && ffprobe -version >/dev/null 2>&1
}

if [ -n "${ARCH_MISMATCH:-}" ]; then
  note_incomplete "$ARCH_MISMATCH"
fi
if [ -n "${VENV_INSTALL:-}" ]; then
  note_incomplete "Installed into a venv: PATH was not persisted, so plain 'reelforge' will not resolve in new terminals/apps and the absolute MCP registration points inside a deletable venv. Deactivate (or 'conda deactivate', outside any Conda environment) and rerun for a permanent user install."
fi
if ! ffmpeg_ok; then
  need_brew "FFmpeg (ffmpeg + ffprobe)"
  "$BREW" install ffmpeg </dev/null || {
    echo "ERROR: 'brew install ffmpeg' failed (see Homebrew output above)."
    echo "Fix Homebrew (brew doctor), or install FFmpeg (ffmpeg + ffprobe) manually, then rerun the installer."
    exit 1
  }
  # The prefix may only now be on PATH (clean Mac): refresh before
  # verifying, so a successful install is not reported as missing.
  find_brew
fi
ffmpeg_ok || {
  echo "ffmpeg/ffprobe still not on PATH after install; open a new terminal and rerun the installer (./install.sh, or the curl command from the README)"
  exit 1
}
# FFmpeg arch: an Intel ffmpeg on Apple Silicon runs via Rosetta
# and native deps mismatch; a universal binary lists both arches.
_ff_host="$(uname -m 2>/dev/null | tr '[:upper:]' '[:lower:]')"
case "$_ff_host" in amd64) _ff_host="x86_64" ;; aarch64) _ff_host="arm64" ;; esac
for _ff_tool in ffmpeg ffprobe; do
  _ff_path="$(command -v "$_ff_tool" 2>/dev/null)" || continue
  _ff_desc="$(file "$_ff_path" 2>/dev/null)" || continue
  case "$_ff_host:$_ff_desc" in
    arm64:*x86_64*)
      case "$_ff_desc" in
        *arm64*) ;;
        *) echo "WARNING: $_ff_tool ($_ff_path) is x86_64 on an arm64 machine (Rosetta emulation)."
           note_incomplete "$_ff_tool is x86_64 on this arm64 machine (Rosetta); install a native arm64 FFmpeg (brew install ffmpeg with the /opt/homebrew brew) and rerun." ;;
      esac ;;
    x86_64:*arm64*)
      case "$_ff_desc" in
        *x86_64*) ;;
        *) echo "WARNING: $_ff_tool ($_ff_path) is arm64 on an x86_64 machine."
           note_incomplete "$_ff_tool is arm64 on this x86_64 machine; install a native x86_64 FFmpeg and rerun." ;;
      esac ;;
  esac
done
unset _ff_host _ff_tool _ff_path _ff_desc
# /usr/bin/git is a Command Line Tools stub on a clean Mac: it exists
# but fails (or prompts) until CLT is installed. Validate by running it.
git_ok() {
  # Validate by execution (git --version), not mere existence.
  git_path="$(command -v git 2>/dev/null)" || return 1
  [ -n "$git_path" ] && "$git_path" --version >/dev/null 2>&1 || return 1
  # Only Apple's /usr/bin/git is a Command Line Tools stub that needs
  # CLT installed; a Homebrew/other git stands on its own.
  if [ "$git_path" = "/usr/bin/git" ]; then
    xcode-select -p >/dev/null 2>&1 || return 1
  fi
  return 0
}
if ! git_ok; then
  echo "Git not usable: the Claude Code plugin marketplace clones via Git."
  find_brew
  if [ -n "$BREW" ]; then
    "$BREW" install git </dev/null || true
    find_brew
  else
    echo "Install the Command Line Tools (xcode-select --install) or Homebrew + git, then rerun."
  fi
  if ! git_ok; then
    echo "WARNING: git still not usable; /plugin marketplace add will fail until Git is installed."
    note_incomplete "Git is not usable: /plugin marketplace add will fail until Git (Homebrew git or Command Line Tools) is installed."
  fi
fi
# Homebrew Python is externally managed (PEP 668), so a user install
# needs --break-system-packages; inside a venv it must NOT be used.
if [ -n "$IN_VENV" ]; then PIP_BREAK=""; else PIP_BREAK="--break-system-packages"; fi
# PIP_REQUIRE_VIRTUALENV / PIP_USER / PYTHONNOUSERSITE inherited from
# the user's environment silently break this install (pip refuses a
# non-venv install, forces --user inside a venv, or disables the user
# site pip is installing into). Clear them for the installer's own
# pip/ensurepip invocations only (env -u), never in the user's shell.
# Upgrade pip ONLY when it is absent or older than 23 (the flag above
# needs pip >= 23.0; older pip rejects it). An ensurepip failure is
# propagated, never swallowed into a later, confusing pip error.
# (Custom pip index/config/proxy and the cleared constraint/binary
# variables were already warned about, redacted, at the top.)
# A pip config FILE (pip.conf) can set index-url/no-deps/find-links with
# no env var at all: surface whatever pip itself reports as configured.
# If pip is not installed yet this probe fails; it is repeated after
# ensurepip below so the config warning is not silently lost.
show_pip_config() {
  PIP_CONFIG_LIST="$(env -u PIP_NO_DEPS -u PIP_REQUIRE_VIRTUALENV -u PIP_USER -u PIP_TARGET -u PIP_PREFIX -u PIP_ROOT -u PYTHONNOUSERSITE -u PYTHONHOME -u PYTHONPATH "$PY" -m pip config list 2>/dev/null)" \
    && PIP_CONFIG_PROBE_OK=1 || PIP_CONFIG_PROBE_OK=0
  if [ -n "$PIP_CONFIG_LIST" ]; then
    echo "WARNING: pip config file settings are in effect for $PY:"
    printf '%s\n' "$PIP_CONFIG_LIST" | tr '\012\015' ' ' | tr -d '\000-\010\013-\037\177' | sed 's#\([cC][oO][oO][kK][iI][eE][sS]\{0,1\}[[:space:]]*:[[:space:]]*\).*#\1***#g;s#\([tT][oO][kK][eE][nN][A-Za-z0-9_-]*[[:space:]]*[:=][[:space:]]*\"\)[^\"]*\"#\1***\"#g;s#\([pP][aA][sS][sS][wW][oO][rR][dD][A-Za-z0-9_-]*[[:space:]]*[:=][[:space:]]*\"\)[^\"]*\"#\1***\"#g;s#\([sS][eE][cC][rR][eE][tT][A-Za-z0-9_-]*[[:space:]]*[:=][[:space:]]*\"\)[^\"]*\"#\1***\"#g;s#\([pP][aA][sS][sS][wW][dD][A-Za-z0-9_-]*[[:space:]]*[:=][[:space:]]*\"\)[^\"]*\"#\1***\"#g' | sed 's#://[^[:space:]]*@\([^[:space:]/]*\)#://***@\1#g;s#\([bB][eE][aA][rR][eE][rR]\)[[:space:]]\{1,\}[^[:space:]]*#\1 ***#g;s#\([bB][aA][sS][iI][cC]\)[[:space:]]\{1,\}[^[:space:]]*#\1 ***#g;s#\([tT][oO][kK][eE][nN]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([tT][oO][kK][eE][nN][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][oO][rR][dD]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][oO][rR][dD][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][cC][rR][eE][tT]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][cC][rR][eE][tT][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([cC][lL][iI][eE][nN][tT][_-][sS][eE][cC][rR][eE][tT]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([cC][lL][iI][eE][nN][tT][_-][sS][eE][cC][rR][eE][tT][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([aA][uU][tT][hH][oO][rR][iI][zZ][aA][tT][iI][oO][nN]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([aA][uU][tT][hH][oO][rR][iI][zZ][aA][tT][iI][oO][nN][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([xX]-[aA][pP][iI]-[kK][eE][yY]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([xX]-[aA][pP][iI]-[kK][eE][yY][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([aA][pP][iI][-_][kK][eE][yY]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([aA][pP][iI][-_][kK][eE][yY][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][dD]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][dD][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([pP][wW][dD]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][wW][dD][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([aA][pP][iI][kK][eE][yY]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g' | sed 's#://[^[:space:]]*@\([^[:space:]/]*\)#://***@\1#g;s#\([aA][pP][iI][kK][eE][yY][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([aA][uU][tT][hH]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([aA][uU][tT][hH][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([cC][rR][eE][dD][eE][nN][tT][iI][aA][lL][sS]\{0,1\}"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([cC][rR][eE][dD][eE][nN][tT][iI][aA][lL][sS]\{0,1\}[[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([cC][oO][oO][kK][iI][eE][sS]\{0,1\}"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([cC][oO][oO][kK][iI][eE][sS]\{0,1\}[[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][sS][sS][iI][oO][nN]\([iI][dD]\)\{0,1\}"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][sS][sS][iI][oO][nN]\([iI][dD]\)\{0,1\}[[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([rR][eE][sS][pP][oO][nN][sS][eE]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([rR][eE][sS][pP][oO][nN][sS][eE][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([pP][rR][iI][vV][aA][tT][eE][_-][kK][eE][yY]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][rR][iI][vV][aA][tT][eE][_-][kK][eE][yY][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([tT][oO][kK][eE][nN][A-Za-z0-9_-]*"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][oO][rR][dD][A-Za-z0-9_-]*"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][cC][rR][eE][tT][A-Za-z0-9_-]*"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][dD][A-Za-z0-9_-]*"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([^:/]\)/tok[^[:space:]/]*#\1/***#g;s#\([^:/]\)/[^[:space:]/]*[_-]tok[^[:space:]/]*#\1/***#g;s#\([^:/]\)/[^[:space:]/]\{8,\}#\1/***#g;s#[^[:space:]:/][^[:space:]:]*:[^[:space:]@/][^[:space:]@]*@\([^[:space:]/]*\)#***@\1#g;s#\([?#]\)[^[:space:]]*#\1***#g'
    echo "If the install fails or installs an unexpected build, check that pip config (pip config list) and rerun."
  fi
}
PIP_CONFIG_PROBE_OK=0
show_pip_config
pip_major() { env -u PIP_NO_DEPS -u PIP_REQUIRE_VIRTUALENV -u PIP_USER -u PIP_TARGET -u PIP_PREFIX -u PIP_ROOT -u PYTHONNOUSERSITE -u PYTHONHOME -u PYTHONPATH "$PY" -m pip --version 2>/dev/null | sed -n 's/^pip \([0-9][0-9]*\)\..*/\1/p'; }
PIP_MAJOR="$(pip_major)"
if [ -z "$PIP_MAJOR" ]; then
  env -u PIP_NO_DEPS -u PIP_REQUIRE_VIRTUALENV -u PIP_USER -u PIP_TARGET -u PIP_PREFIX -u PIP_ROOT -u PYTHONNOUSERSITE -u PYTHONHOME -u PYTHONPATH "$PY" -m ensurepip --upgrade </dev/null || {
    echo "ERROR: pip is missing and ensurepip failed for $PY."
    echo "Repair that Python (brew install python@3.12, or deactivate the venv) and rerun."
    exit 1
  }
  PIP_MAJOR="$(pip_major)"
  [ -n "$PIP_MAJOR" ] || { echo "ERROR: pip still does not run after ensurepip for $PY; repair that Python and rerun."; exit 1; }
  # pip exists now: repeat the config probe if it failed above only
  # because pip was missing.
  if [ "$PIP_CONFIG_PROBE_OK" -eq 0 ]; then show_pip_config; fi
fi
if [ "$PIP_MAJOR" -lt 23 ]; then
  echo "pip $PIP_MAJOR is older than 23 - upgrading it first..."
  if ! env -u PIP_NO_DEPS -u PIP_REQUIRE_VIRTUALENV -u PIP_USER -u PIP_TARGET -u PIP_PREFIX -u PIP_ROOT -u PYTHONNOUSERSITE -u PYTHONHOME -u PYTHONPATH "$PY" -m pip install --no-input --upgrade $PIP_BREAK pip </dev/null 2>/dev/null; then
    _pip_up_out="$(env -u PIP_NO_DEPS -u PIP_REQUIRE_VIRTUALENV -u PIP_USER -u PIP_TARGET -u PIP_PREFIX -u PIP_ROOT -u PYTHONNOUSERSITE -u PYTHONHOME -u PYTHONPATH "$PY" -m pip install --no-input --upgrade pip </dev/null 2>&1)" && _pip_up_status=0 || _pip_up_status=$?
    printf '%s\n' "$_pip_up_out" | tr '\012\015' ' ' | tr -d '\000-\010\013-\037\177' | sed 's#\([cC][oO][oO][kK][iI][eE][sS]\{0,1\}[[:space:]]*:[[:space:]]*\).*#\1***#g;s#\([tT][oO][kK][eE][nN][A-Za-z0-9_-]*[[:space:]]*[:=][[:space:]]*\"\)[^\"]*\"#\1***\"#g;s#\([pP][aA][sS][sS][wW][oO][rR][dD][A-Za-z0-9_-]*[[:space:]]*[:=][[:space:]]*\"\)[^\"]*\"#\1***\"#g;s#\([sS][eE][cC][rR][eE][tT][A-Za-z0-9_-]*[[:space:]]*[:=][[:space:]]*\"\)[^\"]*\"#\1***\"#g;s#\([pP][aA][sS][sS][wW][dD][A-Za-z0-9_-]*[[:space:]]*[:=][[:space:]]*\"\)[^\"]*\"#\1***\"#g' | sed 's#://[^[:space:]]*@\([^[:space:]/]*\)#://***@\1#g;s#\([bB][eE][aA][rR][eE][rR]\)[[:space:]]\{1,\}[^[:space:]]*#\1 ***#g;s#\([bB][aA][sS][iI][cC]\)[[:space:]]\{1,\}[^[:space:]]*#\1 ***#g;s#\([tT][oO][kK][eE][nN]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([tT][oO][kK][eE][nN][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][oO][rR][dD]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][oO][rR][dD][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][cC][rR][eE][tT]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][cC][rR][eE][tT][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([cC][lL][iI][eE][nN][tT][_-][sS][eE][cC][rR][eE][tT]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([cC][lL][iI][eE][nN][tT][_-][sS][eE][cC][rR][eE][tT][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([aA][uU][tT][hH][oO][rR][iI][zZ][aA][tT][iI][oO][nN]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([aA][uU][tT][hH][oO][rR][iI][zZ][aA][tT][iI][oO][nN][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([xX]-[aA][pP][iI]-[kK][eE][yY]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([xX]-[aA][pP][iI]-[kK][eE][yY][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([aA][pP][iI][-_][kK][eE][yY]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([aA][pP][iI][-_][kK][eE][yY][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][dD]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][dD][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([pP][wW][dD]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][wW][dD][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([aA][pP][iI][kK][eE][yY]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g' | sed 's#://[^[:space:]]*@\([^[:space:]/]*\)#://***@\1#g;s#\([aA][pP][iI][kK][eE][yY][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([aA][uU][tT][hH]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([aA][uU][tT][hH][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([cC][rR][eE][dD][eE][nN][tT][iI][aA][lL][sS]\{0,1\}"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([cC][rR][eE][dD][eE][nN][tT][iI][aA][lL][sS]\{0,1\}[[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([cC][oO][oO][kK][iI][eE][sS]\{0,1\}"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([cC][oO][oO][kK][iI][eE][sS]\{0,1\}[[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][sS][sS][iI][oO][nN]\([iI][dD]\)\{0,1\}"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][sS][sS][iI][oO][nN]\([iI][dD]\)\{0,1\}[[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([rR][eE][sS][pP][oO][nN][sS][eE]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([rR][eE][sS][pP][oO][nN][sS][eE][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([pP][rR][iI][vV][aA][tT][eE][_-][kK][eE][yY]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][rR][iI][vV][aA][tT][eE][_-][kK][eE][yY][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([tT][oO][kK][eE][nN][A-Za-z0-9_-]*"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][oO][rR][dD][A-Za-z0-9_-]*"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][cC][rR][eE][tT][A-Za-z0-9_-]*"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][dD][A-Za-z0-9_-]*"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([^:/]\)/tok[^[:space:]/]*#\1/***#g;s#\([^:/]\)/[^[:space:]/]*[_-]tok[^[:space:]/]*#\1/***#g;s#\([^:/]\)/[^[:space:]/]\{8,\}#\1/***#g;s#[^[:space:]:/][^[:space:]:]*:[^[:space:]@/][^[:space:]@]*@\([^[:space:]/]*\)#***@\1#g;s#\([?#]\)[^[:space:]]*#\1***#g'
    [ "$_pip_up_status" -eq 0 ] || { echo "ERROR: could not upgrade pip with $PY; fix pip (or install Python 3.12 via brew) and rerun."; exit 1; }
  fi
fi
# Prefer the [transcribe] extra, but never abort the core install if it
# cannot build/install on this Python (e.g. no faster-whisper wheel yet
# for a brand-new Python): fall back to the core package and say so.
# Pin to this plugin's version so CLI and plugin cannot skew. The
# "latest" fallback is ONLY for a pin that does not exist on the index
# yet ("No matching distribution"): any other pip failure (network,
# auth, a broken custom index, a build error) must surface as itself,
# never be masked by silently installing a different version.
PIP_OUT=""
pip_install() {
  # Capture output so the failure can be classified; echo it either
  # way so the original pip error is never swallowed.
  PIP_OUT="$(env -u PIP_NO_DEPS -u PIP_REQUIRE_VIRTUALENV -u PIP_USER -u PIP_TARGET -u PIP_PREFIX -u PIP_ROOT -u PYTHONNOUSERSITE -u PYTHONHOME -u PYTHONPATH "$PY" -m pip install --no-input --upgrade $PIP_BREAK "$1" </dev/null 2>&1)" && pip_status=0 || pip_status=$?
  printf '%s\n' "$PIP_OUT" | tr '\012\015' ' ' | tr -d '\000-\010\013-\037\177' | sed 's#\([cC][oO][oO][kK][iI][eE][sS]\{0,1\}[[:space:]]*:[[:space:]]*\).*#\1***#g;s#\([tT][oO][kK][eE][nN][A-Za-z0-9_-]*[[:space:]]*[:=][[:space:]]*\"\)[^\"]*\"#\1***\"#g;s#\([pP][aA][sS][sS][wW][oO][rR][dD][A-Za-z0-9_-]*[[:space:]]*[:=][[:space:]]*\"\)[^\"]*\"#\1***\"#g;s#\([sS][eE][cC][rR][eE][tT][A-Za-z0-9_-]*[[:space:]]*[:=][[:space:]]*\"\)[^\"]*\"#\1***\"#g;s#\([pP][aA][sS][sS][wW][dD][A-Za-z0-9_-]*[[:space:]]*[:=][[:space:]]*\"\)[^\"]*\"#\1***\"#g' | sed 's#://[^[:space:]]*@\([^[:space:]/]*\)#://***@\1#g;s#\([bB][eE][aA][rR][eE][rR]\)[[:space:]]\{1,\}[^[:space:]]*#\1 ***#g;s#\([bB][aA][sS][iI][cC]\)[[:space:]]\{1,\}[^[:space:]]*#\1 ***#g;s#\([tT][oO][kK][eE][nN]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([tT][oO][kK][eE][nN][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][oO][rR][dD]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][oO][rR][dD][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][cC][rR][eE][tT]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][cC][rR][eE][tT][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([cC][lL][iI][eE][nN][tT][_-][sS][eE][cC][rR][eE][tT]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([cC][lL][iI][eE][nN][tT][_-][sS][eE][cC][rR][eE][tT][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([aA][uU][tT][hH][oO][rR][iI][zZ][aA][tT][iI][oO][nN]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([aA][uU][tT][hH][oO][rR][iI][zZ][aA][tT][iI][oO][nN][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([xX]-[aA][pP][iI]-[kK][eE][yY]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([xX]-[aA][pP][iI]-[kK][eE][yY][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([aA][pP][iI][-_][kK][eE][yY]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([aA][pP][iI][-_][kK][eE][yY][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][dD]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][dD][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([pP][wW][dD]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][wW][dD][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([aA][pP][iI][kK][eE][yY]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g' | sed 's#://[^[:space:]]*@\([^[:space:]/]*\)#://***@\1#g;s#\([aA][pP][iI][kK][eE][yY][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([aA][uU][tT][hH]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([aA][uU][tT][hH][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([cC][rR][eE][dD][eE][nN][tT][iI][aA][lL][sS]\{0,1\}"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([cC][rR][eE][dD][eE][nN][tT][iI][aA][lL][sS]\{0,1\}[[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([cC][oO][oO][kK][iI][eE][sS]\{0,1\}"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([cC][oO][oO][kK][iI][eE][sS]\{0,1\}[[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][sS][sS][iI][oO][nN]\([iI][dD]\)\{0,1\}"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][sS][sS][iI][oO][nN]\([iI][dD]\)\{0,1\}[[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([rR][eE][sS][pP][oO][nN][sS][eE]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([rR][eE][sS][pP][oO][nN][sS][eE][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([pP][rR][iI][vV][aA][tT][eE][_-][kK][eE][yY]"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][rR][iI][vV][aA][tT][eE][_-][kK][eE][yY][[:space:]]\{1,\}\)[^[:space:]]*#\1***#g;s#\([tT][oO][kK][eE][nN][A-Za-z0-9_-]*"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][oO][rR][dD][A-Za-z0-9_-]*"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([sS][eE][cC][rR][eE][tT][A-Za-z0-9_-]*"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([pP][aA][sS][sS][wW][dD][A-Za-z0-9_-]*"\{0,1\}[[:space:]]*[:=][[:space:]]*"\{0,1\}\)[^[:space:]]*#\1***#g;s#\([^:/]\)/tok[^[:space:]/]*#\1/***#g;s#\([^:/]\)/[^[:space:]/]*[_-]tok[^[:space:]/]*#\1/***#g;s#\([^:/]\)/[^[:space:]/]\{8,\}#\1/***#g;s#[^[:space:]:/][^[:space:]:]*:[^[:space:]@/][^[:space:]@]*@\([^[:space:]/]*\)#***@\1#g;s#\([?#]\)[^[:space:]]*#\1***#g'
  return $pip_status
}
pip_version_missing() {
  # Only OUR pin missing counts: a dependency without a wheel produces
  # the same pip phrases naming the dependency, and falling back to
  # unpinned latest would skew CLI vs plugin for no reason.
  case "$PIP_OUT" in
    *"No matching distribution found for reelforge-claude-code"*"=="*) return 0 ;;
    *"Could not find a version that satisfies the requirement reelforge-claude-code"*"=="*) return 0 ;;
    *) return 1 ;;
  esac
}
pip_fail_incomplete() {
  echo "ERROR: pip install failed (original pip error above); not falling back to a different version."
  note_incomplete "pip install of $1 failed; fix the pip error above (index/network/auth) and rerun the installer."
  echo ""
  echo "INCOMPLETE INSTALL - these items still need attention:$INCOMPLETE"
  exit 2
}
TRANSCRIBE_OK=""
if pip_install "reelforge-claude-code[transcribe]==6.4.68"; then
  TRANSCRIBE_OK=1
elif pip_version_missing; then
  # Fail closed: never silently install a different version than
  # the pinned one this installer was reviewed for. Opt in with
  # REELFORGE_ALLOW_LATEST=1 to accept latest instead.
  if [ "${REELFORGE_ALLOW_LATEST:-}" = "1" ]; then
    echo "Pinned 6.4.68 not on the index yet; REELFORGE_ALLOW_LATEST=1 set, trying latest [transcribe]..."
    if pip_install "reelforge-claude-code[transcribe]"; then TRANSCRIBE_OK=1; fi
  else
    echo "Pinned 6.4.68 is not on the index yet; NOT falling back to latest (set REELFORGE_ALLOW_LATEST=1 to accept a different version)."
  fi
fi
if [ -n "$TRANSCRIBE_OK" ] && ! env -u PIP_NO_DEPS -u PIP_REQUIRE_VIRTUALENV -u PIP_USER -u PIP_TARGET -u PIP_PREFIX -u PIP_ROOT -u PYTHONNOUSERSITE -u PYTHONHOME -u PYTHONPATH "$PY" -c "import faster_whisper" 2>/dev/null; then
  echo "WARNING: pip reported success for [transcribe] but faster_whisper does not import in $PY (PIP_NO_DEPS or a pip config no-deps can cause this)."
  TRANSCRIBE_OK=""
fi
if [ -z "$TRANSCRIBE_OK" ]; then
  echo "WARNING: reelforge-claude-code[transcribe] could not be installed on this Python."
  echo "Installing the core package instead: editing/rendering works, but transcription"
  echo "(faster-whisper) will be UNAVAILABLE until you install the extra on Python 3.11-3.12:"
  # Single-quoted for the login shell: a $ or backtick in the path
  # would expand inside double quotes when pasted. -P = safe-path,
  # so a module in the cwd cannot hijack pip.
  if [ "$(basename "${SHELL:-zsh}")" = "fish" ]; then
    PY_SQ="'$(printf '%s' "$PY" | sed -e 's/\\/\\\\/g' -e "s/'/\\\\'/g")'"
  else
    PY_SQ="'$(printf '%s' "$PY" | sed "s/'/'\\\\''/g")'"
  fi
  echo "  $PY_SQ -P -m pip install 'reelforge-claude-code[transcribe]==6.4.68'  (with THIS install's interpreter, $PY, on Python 3.11-3.12; add --break-system-packages only for Homebrew Python, PEP 668; never assume a python3.12 on PATH is the interpreter reelforge runs on)"
  note_incomplete "Transcription extra ([transcribe]/faster-whisper) not installed; core package only."
  if pip_install "reelforge-claude-code==6.4.68"; then
    :
  elif pip_version_missing; then
    if [ "${REELFORGE_ALLOW_LATEST:-}" = "1" ]; then
      echo "Pinned 6.4.68 not on the index yet; REELFORGE_ALLOW_LATEST=1 set, trying latest core package..."
      pip_install "reelforge-claude-code" || pip_fail_incomplete "reelforge-claude-code (latest)"
    else
      pip_fail_incomplete "reelforge-claude-code==6.4.68 (pinned version not on the index yet; set REELFORGE_ALLOW_LATEST=1 to accept latest)"
    fi
  else
    pip_fail_incomplete "reelforge-claude-code==6.4.68"
  fi
fi
# pip may put the reelforge command in a scripts dir that is not on
# PATH (user-site or the brew prefix). Persist it in the login shell's
# profile (zsh ~/.zprofile, bash ~/.bash_profile, fish config.fish;
# idempotent: keyed on the exact line) and use it this session.
# Locate the REAL executable: framework Python without write access
# falls back to a user install (~/Library/Python/3.x/bin), which the
# default scripts scheme does not report.
SCRIPTS="$(env -u PYTHONHOME -u PYTHONPATH "$PY" -c '
import os, site, subprocess, sysconfig
PIN = "6.4.68"
cands = [sysconfig.get_path("scripts")]
try:
    cands.append(sysconfig.get_path("scripts", "osx_framework_user"))
except Exception:
    pass
cands.append(os.path.join(site.getuserbase(), "bin"))
existing = [c for c in dict.fromkeys(cands)
            if c and os.path.isfile(os.path.join(c, "reelforge"))
            and os.access(os.path.join(c, "reelforge"), os.X_OK)]
# Prefer the candidate whose reelforge actually reports the pinned
# version: a stale install in an earlier candidate dir must not win
# over the one pip just installed. Fall back to the first existing.
for c in existing:
    try:
        out = subprocess.run([os.path.join(c, "reelforge"), "--version"],
                             capture_output=True, text=True, timeout=10)
    except Exception:
        continue
    if out.returncode == 0 and out.stdout.strip() == PIN:
        print(c); break
else:
    print(existing[0] if existing else cands[0])
')"
# find_brew only put the Homebrew prefix on THIS session's PATH
# (eval shellenv). Presence of the prefix bin on the inherited PATH
# proves nothing about PRECEDENCE: a shadowing ffmpeg/git earlier on
# PATH still wins in new terminals. So persist the shellenv eval in
# the same profile as the scripts dir below whenever the exact line
# is absent -- shellenv prepends, which fixes precedence -- or say so
# via note_incomplete.
# A ':' or newline inside the scripts dir / brew prefix cannot be a
# PATH entry (':' is the separator, a newline breaks the profile
# line): persisting it would write a broken export. Refuse to
# persist, say so via INCOMPLETE, and give the manual instruction.
SCRIPTS_PATH_OK=1
case "$SCRIPTS" in
  *:*|*"
"*) SCRIPTS_PATH_OK="" ;;
esac
if [ -n "$SCRIPTS" ] && [ -z "$IN_VENV" ] && [ -z "$SCRIPTS_PATH_OK" ]; then
  echo "WARNING: the scripts dir '$SCRIPTS' contains ':' or a newline, so it cannot be persisted as a PATH entry; PATH was NOT persisted."
  note_incomplete "PATH was not persisted: the scripts dir '$SCRIPTS' contains ':' or a newline, which breaks PATH entries. Manually reinstall Python/ReelForge under a path without ':' or newline (or always invoke the absolute path '$SCRIPTS/reelforge'); plain 'reelforge' will not resolve in new terminals/apps until then."
fi
BREW_PATH_OK=1
case "$BREW_BIN" in
  *:*|*"
"*) BREW_PATH_OK="" ;;
esac
BREW_PERSIST=""
if [ -n "$BREW" ] && [ -n "$BREW_BIN" ] && [ -n "$BREW_PATH_OK" ]; then
  BREW_PERSIST=1
elif [ -n "$BREW" ] && [ -n "$BREW_BIN" ]; then
  echo "WARNING: the Homebrew prefix '$BREW_BIN' contains ':' or a newline, so it cannot be persisted as a PATH entry; Homebrew PATH was NOT persisted."
  note_incomplete "Homebrew prefix '$BREW_BIN' was not persisted: it contains ':' or a newline, which breaks PATH entries. Manually move/reinstall Homebrew under a path without ':' or newline, or add its tools to PATH by another means, or brew-installed ffmpeg/ffprobe will not resolve in new terminals."
fi
# Compute the login shell BEFORE the profile block: the final MCP
# registration commands are quoted for it (fish escaping differs)
# even when the profile block below is skipped (no HOME, venv, ...).
LOGIN_SHELL=$(basename "${SHELL:-zsh}")
if [ -n "$HOME" ] && { [ -n "$BREW_PERSIST" ] || { [ -n "$SCRIPTS" ] && [ -z "$IN_VENV" ] && [ -n "$SCRIPTS_PATH_OK" ]; }; }; then
  # $SHELL is the login shell even under curl|bash. Writing only
  # ~/.zprofile silently failed bash/fish users: success printed,
  # 'reelforge' unresolved in their new terminals.
  LOGIN_SHELL=$(basename "${SHELL:-zsh}")
  EXPORT_LINE=""; BREW_LINE=""
  case "$LOGIN_SHELL" in
    zsh)
      case "${ZDOTDIR:-}" in
        /*) PROFILE="$ZDOTDIR/.zprofile"; PROFILE_NAME="$ZDOTDIR/.zprofile" ;;
        "") PROFILE="$HOME/.zprofile"; PROFILE_NAME="~/.zprofile" ;;
        *) PROFILE="$HOME/$ZDOTDIR/.zprofile"; PROFILE_NAME="~/$ZDOTDIR/.zprofile" ;;
      esac ;;
    bash)
      # bash reads the FIRST of .bash_profile/.bash_login/.profile.
      # Append to whichever it will actually read: creating a new
      # .bash_profile when only .profile exists would SHADOW that
      # .profile (bash would stop reading it entirely).
      if [ -f "$HOME/.bash_profile" ]; then
        PROFILE="$HOME/.bash_profile"; PROFILE_NAME="~/.bash_profile"
      elif [ -f "$HOME/.bash_login" ]; then
        PROFILE="$HOME/.bash_login"; PROFILE_NAME="~/.bash_login"
      elif [ -f "$HOME/.profile" ]; then
        PROFILE="$HOME/.profile"; PROFILE_NAME="~/.profile"
      else
        PROFILE="$HOME/.bash_profile"; PROFILE_NAME="~/.bash_profile"
      fi ;;
    fish)
      case "${XDG_CONFIG_HOME:-}" in
        /*) PROFILE="$XDG_CONFIG_HOME/fish/config.fish"
            PROFILE_NAME="$XDG_CONFIG_HOME/fish/config.fish" ;;
        *) PROFILE="$HOME/.config/fish/config.fish"
           PROFILE_NAME="~/.config/fish/config.fish" ;;
      esac ;;
    *) PROFILE=""; PROFILE_NAME="" ;;
  esac
  if [ -n "$PROFILE" ] && [ -e "$PROFILE" ] && [ ! -f "$PROFILE" ]; then
    echo "WARNING: $PROFILE exists but is not a regular file; PATH was not persisted there."
    note_incomplete "PATH was not persisted: $PROFILE_NAME is not a regular file (symlink to a device/FIFO?); replace it with a regular profile file or add the export line manually."
    PROFILE=""
  fi
  if [ -n "$SCRIPTS" ] && [ -z "$IN_VENV" ] && [ -n "$SCRIPTS_PATH_OK" ]; then
    if [ "$LOGIN_SHELL" = "fish" ]; then
      # fish single quotes escape only \' and \\ (POSIX '\'' is wrong).
      ESCAPED=$(printf '%s' "$SCRIPTS" | sed -e 's/\\/\\\\/g' -e "s/'/\\\\'/g")
    else
      ESCAPED=$(printf '%s' "$SCRIPTS" | sed "s/'/'\\\\''/g")
    fi
    if [ "$LOGIN_SHELL" = "fish" ]; then
      # --move: without it an already-listed path keeps its old
      # position in fish_user_paths, so the A/B/A order repair
      # below never took effect for fish.
      EXPORT_LINE="fish_add_path --move '$ESCAPED'"
    else
      EXPORT_LINE="export PATH='$ESCAPED':\$PATH"
    fi
    if [ -z "$PROFILE" ]; then
      echo "WARNING: unknown login shell '$LOGIN_SHELL'; PATH was not persisted. Add this line to your shell profile manually:"
      echo "  $EXPORT_LINE"
      note_incomplete "PATH was not persisted (unknown login shell $LOGIN_SHELL); add the line above manually or plain 'reelforge' will not resolve in new terminals/apps."
    # A COMMENTED-OUT copy of the line does not count as installed.
    elif ! RF_LINE="$EXPORT_LINE" awk 'BEGIN { line = ENVIRON["RF_LINE"] } { s = $0; sub(/\r$/, "", s); sub(/^[ \t]+/, "", s); if (s == line) found = 1 } END { exit !found }' "$PROFILE" 2>/dev/null; then
      mkdir -p "$(dirname "$PROFILE")" 2>/dev/null || true
      if printf '\n# ReelForge PATH (added by install.sh)\n%s\n' "$EXPORT_LINE" >> "$PROFILE" 2>/dev/null; then
        echo "Added $SCRIPTS to PATH in $PROFILE_NAME (new terminal sessions; $LOGIN_SHELL login shells)."
      else
        echo "WARNING: could not write $PROFILE; add this line to your shell profile manually:"
        echo "  $EXPORT_LINE"
        note_incomplete "PATH was not persisted to $PROFILE_NAME; add the export line above manually or plain 'reelforge' will not resolve in new terminals/apps."
      fi
    fi
  elif [ -z "$SCRIPTS" ] && [ -z "$IN_VENV" ] && [ -n "$SCRIPTS_PATH_OK" ]; then
    echo "WARNING: scripts dir could not be determined; PATH was not persisted to your shell profile."
    note_incomplete "PATH was not persisted to your shell profile (scripts dir unknown); plain 'reelforge' may not resolve in new terminals/apps."
  fi
  if [ -n "$BREW_PERSIST" ]; then
    if [ "$LOGIN_SHELL" = "fish" ]; then
      BREW_ESCAPED=$(printf '%s' "$BREW" | sed -e 's/\\/\\\\/g' -e "s/'/\\\\'/g")
      BREW_LINE="'$BREW_ESCAPED' shellenv | source"
    else
      BREW_ESCAPED=$(printf '%s' "$BREW" | sed "s/'/'\\\\''/g")
      BREW_LINE="eval \"\$('$BREW_ESCAPED' shellenv)\""
    fi
    if [ -z "$PROFILE" ]; then
      echo "WARNING: unknown login shell '$LOGIN_SHELL'; Homebrew PATH was not persisted. Add this line to your shell profile manually:"
      echo "  $BREW_LINE"
      note_incomplete "Homebrew prefix $BREW_BIN was not persisted (unknown login shell $LOGIN_SHELL); add the shellenv line above manually or brew-installed ffmpeg/ffprobe will not resolve in new terminals."
    elif RF_LINE="$BREW_LINE" awk 'BEGIN { line = ENVIRON["RF_LINE"] } { s = $0; sub(/\r$/, "", s); sub(/^[ \t]+/, "", s); if (s == line) found = 1 } END { exit !found }' "$PROFILE" 2>/dev/null; then
      : # Already persisted: the EXACT shellenv line is in the profile.
        # A mere substring mention of the prefix (a commented line, a
        # PATH export appending it last, a longer path containing it)
        # does not count -- it does not give shellenv precedence.
        # Idempotent: no duplicate exact line.
    else
      mkdir -p "$(dirname "$PROFILE")" 2>/dev/null || true
      if printf '\n# Homebrew PATH (added by install.sh)\n%s\n' "$BREW_LINE" >> "$PROFILE" 2>/dev/null; then
        echo "Added Homebrew shellenv ($BREW_BIN) to $PROFILE_NAME (new terminal sessions; $LOGIN_SHELL login shells)."
      else
        echo "WARNING: could not write $PROFILE; add this line to your shell profile manually:"
        echo "  $BREW_LINE"
        note_incomplete "Homebrew prefix $BREW_BIN was not persisted to $PROFILE_NAME; add the shellenv line above manually or brew-installed ffmpeg/ffprobe will not resolve in new terminals."
      fi
    fi
  fi
  # Order matters: every managed line prepends, so the LAST one in
  # the profile wins in new terminals. The current scripts export
  # must therefore come after the Homebrew shellenv line AND after
  # any older scripts export an earlier install left behind: in an
  # A/B/A flip-flop (Python 3.11 -> 3.12 -> 3.11) the current line
  # already exists early in the file, so "append if absent" alone
  # would leave the stale B export last and winning. Move the
  # current export to the end of the profile whenever a managed
  # line follows it (brew shellenv included, so it stays before).
  if [ -n "$PROFILE" ] && [ -n "$EXPORT_LINE" ] && [ -f "$PROFILE" ]; then
    if ! env -u PYTHONHOME -u PYTHONPATH "$PY" - "$PROFILE" "$BREW_LINE" "$EXPORT_LINE" <<'PYEOF2'
import os, re, shutil, sys, tempfile
path, brew, export = sys.argv[1], sys.argv[2], sys.argv[3]
# Resolve a symlinked profile (dotfiles repo) up front: os.replace on
# the link path would replace the symlink itself with a regular file
# and leave the real profile in the wrong order.
path = os.path.realpath(path)
# surrogateescape + newline="": a latin-1 comment or CRLF endings
# in a pt-BR profile must survive the repair byte-for-byte; strict
# utf-8 raised and the wrong order silently stayed.
if os.path.getsize(path) > 1048576:
    raise SystemExit("profile too large to repair safely (>1 MiB)")
if os.stat(path).st_nlink > 1:
    print("WARNING: profile has hardlinks; the order repair rewrites it via os.replace, so other hardlinked copies will not see the change.")
lines = open(path, encoding="utf-8", errors="surrogateescape", newline="").read().splitlines(keepends=True)
MARKER = "# ReelForge PATH (added by install.sh)"
# Managed = the exact current lines, any earlier installer's scripts
# export (POSIX or fish form), or any brew shellenv line (an old
# prefix's shellenv after the export prepends that prefix last).
EXPORT_RE = re.compile(r"^export PATH='(?:[^']|'\\'')*':\$PATH$")
FISH_RE = re.compile(r"^fish_add_path (?:--move )?'([^'\\]|\\.)*'$")
BREW_RE = re.compile(
    r"^(?:eval \"\$\((?:'(?:[^']|'\\'')*'|[^\s)]*brew[^\s)]*) shellenv\)\""
    r"|(?:'(?:[^']|'\\'')*brew(?:[^']|'\\'')*'|[^\s]*brew[^\s]*) shellenv \| source)$")
def is_managed_at(i):
    text = lines[i].strip()
    if not text:
        return False
    if text in (export, brew) or BREW_RE.match(text):
        return True
    # Only installer-written exports are managed: they sit directly
    # under the ReelForge marker. A user's own intentional prepend
    # later in the profile must keep the precedence they chose --
    # treating it as managed moved our export after it.
    return bool((EXPORT_RE.match(text) or FISH_RE.match(text))
                and i > 0 and lines[i - 1].strip() == MARKER)
def last_idx(target):
    # LAST occurrence decides precedence: a duplicate shellenv line
    # after the export still prepends brew after it in new terminals.
    if not target:
        return None
    hits = [i for i, l in enumerate(lines) if l.strip() == target]
    return hits[-1] if hits else None
def managed_last():
    hits = [i for i in range(len(lines)) if is_managed_at(i)]
    return hits[-1] if hits else None
ei = last_idx(export)
had_brew = last_idx(brew) is not None
if ei is not None and managed_last() is not None and managed_last() > ei:
    # Re-append the current export at the end: drop every copy of it
    # (and its marker comment), then append one copy last, so no
    # older managed export or shellenv line can shadow it. A marker
    # is re-added only if one was removed, never invented.
    removed = [i for i, l in enumerate(lines) if l.strip() == export]
    had_marker = any(i > 0 and lines[i - 1].strip() == MARKER
                     for i in removed)
    ending = "\r\n" if lines[removed[-1]].endswith("\r\n") else "\n"
    drop = set(removed)
    drop.update(i - 1 for i in removed
                if i > 0 and lines[i - 1].strip() == MARKER)
    lines = [l for i, l in enumerate(lines) if i not in drop]
    # The new last line may lack a trailing newline: terminate it
    # before appending, or it merges with the export line.
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += ending
    if had_marker:
        lines.append(MARKER + ending)
    lines.append(export + ending)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path) or ".")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", errors="surrogateescape", newline="") as fh:
            fh.writelines(lines)
        # mkstemp creates 0600: preserve the profile's original mode.
        shutil.copymode(path, tmp)
        os.replace(tmp, path)
        tmp = None
    finally:
        if tmp is not None and os.path.exists(tmp):
            os.unlink(tmp)
    lines = open(path, encoding="utf-8", errors="surrogateescape", newline="").read().splitlines(keepends=True)
    nb, ne = last_idx(brew), last_idx(export)
    # Export must survive and end last; brew must survive (and stay
    # before it) only if it was in the profile to begin with.
    if ((nb is None or ne is None) and (had_brew or ne is None)) \
            or managed_last() != ne or (nb is not None and nb > ne):
        raise SystemExit("profile order still wrong after repair")
    print("Moved the current ReelForge scripts export to the end of "
          + path + " so no older export or shellenv line shadows it.")
PYEOF2
    then
      echo "WARNING: could not fix the line order in $PROFILE (the current scripts export must come after the brew shellenv line and any older scripts export)."
      note_incomplete "Profile line order in $PROFILE_NAME could not be repaired; move the current ReelForge scripts export to the end of the profile manually (after the Homebrew shellenv line and any older scripts export) or a stale reelforge may win in new terminals."
    fi
  fi
elif [ -z "$IN_VENV" ] && [ -n "$SCRIPTS_PATH_OK" ]; then
  echo "WARNING: HOME or scripts dir could not be determined; PATH was not persisted to your shell profile."
  note_incomplete "PATH was not persisted to your shell profile (HOME/scripts unknown); plain 'reelforge' may not resolve in new terminals/apps."
fi
if [ -n "$BREW_PERSIST" ] && [ -z "$HOME" ]; then
  BREW_SQ=$(printf '%s' "$BREW" | sed "s/'/'\\''/g")
  note_incomplete "Homebrew prefix $BREW_BIN was not persisted (HOME unknown); add eval \"\$('$BREW_SQ' shellenv)\" to your shell profile manually or brew-installed ffmpeg/ffprobe will not resolve in new terminals."
fi
# A prerequisite that only resolves via a PATH entry exported in
# THIS session (manual export, app-injected PATH) is a false green:
# the profile above persists only the scripts dir + Homebrew prefix.
# Persisted here = system dirs, the Homebrew prefix, the scripts
# dir, or a directory named in a shell profile.
for tool in ffmpeg ffprobe git; do
  tool_path="$(command -v "$tool" 2>/dev/null || true)"
  [ -n "$tool_path" ] || continue
  tool_dir="$(dirname "$tool_path")"
  case "$tool_dir" in
    /usr/bin|/bin|/usr/sbin|/sbin|"$BREW_BIN"|"$SCRIPTS") continue ;;
  esac
  # Only the LOGIN shell's profile counts, and only a REACHABLE
  # line in a form that actually puts the dir on PATH:
  # `export PATH=...dir...`, `fish_add_path ...dir...` (or fish
  # `set ... PATH ...dir...`), or a brew `shellenv` line for the
  # prefix bin. A mere mention (echo, a comment, FOO=dir, a longer
  # path containing it), another shell's profile, or a line after
  # a top-level return/exit (never executed when sourced) is a
  # false green -- new terminals still cannot find the tool.
  tool_persisted=""
  if [ -n "${PROFILE:-}" ] && [ -f "$PROFILE" ] && RF_DIR="$tool_dir" awk '
    BEGIN { dir = ENVIRON["RF_DIR"] }
    { s = $0; sub(/\r$/, "", s); sub(/^[ \t]+/, "", s)
      if (s ~ /^(return|exit)([ \t;]|$)/) exit
      if (substr(s, 1, 1) == "#") next
      form = (s ~ /^export[ \t]+PATH=/ || s ~ /^PATH=/ \
              || s ~ /^fish_add_path([ \t]|$)/ \
              || s ~ /^set[ \t]+(-[A-Za-z]+[ \t]+)*PATH([ \t]|$)/)
      shellenv = (s ~ /shellenv/ && index(s, dir "/brew") > 0)
      if (!form && !shellenv) next
      if (shellenv) { found = 1; next }
      rest = s
      while ((i = index(rest, dir)) > 0) {
        before = (i > 1) ? substr(rest, i - 1, 1) : " "
        after = substr(rest, i + length(dir), 1)
        if (before ~ /['"'"'"":= \t]/ && (after == "" || after ~ /['"'"'"": \t]/)) found = 1
        rest = substr(rest, i + length(dir))
      } }
    END { exit !found }' "$PROFILE" 2>/dev/null; then
    tool_persisted=1
  fi
  if [ -z "$tool_persisted" ]; then
    echo "WARNING: $tool resolves only via this session's PATH ($tool_path); its directory is not persisted in your shell profile, so new terminals/apps will not find it."
    note_incomplete "$tool only resolves via this session's PATH ($tool_path), which is not persisted in your shell profile: add $tool_dir to your shell profile PATH (or install $tool via Homebrew) or new terminals/apps will not find it."
  fi
done
# Session PATH: PREPEND segment-exact (also for a venv install, whose
# bin/ is not persisted) so an older reelforge cannot shadow this one.
# Skipped when the scripts dir contains ':'/newline: it cannot be a
# PATH entry at all (INCOMPLETE above, exit 2 at the end).
EXPECTED="$SCRIPTS/reelforge"
if [ -n "$SCRIPTS_PATH_OK" ]; then
case ":$PATH:" in
  *":$SCRIPTS:"*)
    PATH="$SCRIPTS:$(printf '%s' "$PATH" | RF_DROP="$SCRIPTS" awk -v RS=: -v ORS=: 'BEGIN { drop = ENVIRON["RF_DROP"] } $0 != drop && $0 != ""' | sed 's/:$//')"
    ;;
  *) PATH="$SCRIPTS:$PATH" ;;
esac
export PATH; hash -r 2>/dev/null || true
RESOLVED="$(command -v reelforge || true)"
if [ "$RESOLVED" != "$EXPECTED" ]; then
  echo "ERROR: reelforge resolves to '${RESOLVED:-<not found>}', not the just-installed $EXPECTED."
  # A pip config target/prefix/root redirects where pip installs, so
  # the command never lands in $SCRIPTS: when pip config was reported
  # above, name that as the likely cause instead of only accusing an
  # older install of shadowing it on PATH. (The PIP_TARGET/PIP_PREFIX/
  # PIP_ROOT env vars are already cleared; a config FILE is not.)
  case "${PIP_CONFIG_LIST:-}" in
    *".target="*|*".prefix="*|*".root="*|\
    "target="*|*" target="*|\
    "prefix="*|*" prefix="*|\
    "root="*|*" root="*)
      echo "Likely cause: your pip config sets target/prefix/root (see the pip"
      echo "config reported above), so pip installed ReelForge into that location"
      echo "instead of $SCRIPTS. Remove/adjust that target/prefix/root in your"
      echo "pip config (pip config list) and rerun the installer."
      ;;
    ?*)
      echo "Note: pip config settings were reported above; check them for a"
      echo "target/prefix/root entry (pip config list), which would make pip"
      echo "install into that location instead of $SCRIPTS, before blaming"
      echo "PATH shadowing."
      ;;
  esac
  echo "Otherwise an older install may be shadowing it on PATH (plugin commands"
  echo "and the MCP server call plain 'reelforge'). Fix with:"
  SCRIPTS_SQ=$(printf '%s' "$SCRIPTS" | sed "s/'/'\\''/g")
  echo "export PATH='$SCRIPTS_SQ':\$PATH (then reopen the app) and rerun the installer."
  exit 1
fi
fi
INSTALLED_VERSION="$(env -u PYTHONHOME -u PYTHONPATH "$EXPECTED" --version)" || {
  echo "ERROR: $EXPECTED --version failed; the installed CLI does not run."
  echo "Repair that Python/install and rerun the installer."
  exit 1
}
if [ "$INSTALLED_VERSION" != "6.4.68" ]; then
  echo "WARNING: reelforge --version reports $INSTALLED_VERSION, not the plugin pin 6.4.68 (CLI/plugin skew)."
  note_incomplete "CLI version $INSTALLED_VERSION != plugin pin 6.4.68; rerun the installer once 6.4.68 is on PyPI so CLI and plugin match."
else
  echo "Verified: $EXPECTED (reelforge --version = 6.4.68)."
fi
# Capture the doctor exit instead of dying on it (set -e): the plugin/MCP
# instructions below and the INCOMPLETE summary must still print.
DOCTOR_EXIT=0
env -u PYTHONHOME -u PYTHONPATH "$EXPECTED" doctor </dev/null || DOCTOR_EXIT=$?
if [ "$DOCTOR_EXIT" -ne 0 ]; then
  echo "WARNING: reelforge doctor failed (exit $DOCTOR_EXIT); see its output above."
  _ffmpeg_full_hint="install a full FFmpeg build and make sure it precedes the lean one on PATH"
  if [ -n "${BREW:-}" ] && [ -x "$BREW" ]; then
    _ffmpeg_full_hint="install a full build (brew install ffmpeg-full, keg-only: put $("$BREW" --prefix ffmpeg-full 2>/dev/null)/bin first on PATH) and make sure it precedes the lean one on PATH"
  fi
  note_incomplete "reelforge doctor failed (exit $DOCTOR_EXIT): if it reports missing FFmpeg encoders/filters (libx264/libass etc.), your FFmpeg build is too lean - $_ffmpeg_full_hint; then rerun 'reelforge doctor'."
fi
echo "CLI installed. One more step: the pip package does NOT include the Claude Code plugin (commands/skills/agents/hook)."
echo "In Claude Code, run:  /plugin marketplace add rogerpimenteladv/reelforge-claude-code"
echo "then:                 /plugin install reelforge-claude-code@reelforge"
echo "(Plugin commands are namespaced: /reelforge-claude-code:doctor.)"
# Quote for the LOGIN shell the user will paste into: fish single
# quotes escape only \' and \\ (the POSIX '\'' form is wrong
# there and breaks on an apostrophe in the path).
if [ "$LOGIN_SHELL" = "fish" ]; then
  EXPECTED_SQ="'$(printf '%s' "$EXPECTED" | sed -e 's/\\/\\\\/g' -e "s/'/\\\\'/g")'"
else
  EXPECTED_SQ="'$(printf '%s' "$EXPECTED" | sed "s/'/'\\\\''/g")'"
fi
echo "Codex Desktop (no plugin): in your own project, register the MCP server globally with:"
echo "  codex mcp add reelforge -- $EXPECTED_SQ mcp"
echo "(Absolute path on purpose: a GUI/launchd-launched app does not inherit your"
echo "shell PATH or ~/.zprofile, so plain 'reelforge' may not resolve inside it.)"
echo "and copy AGENTS.md and CLAUDE.md from the repo clone into your project (or open the clone itself, where .codex/config.toml registers it once the project is trusted in Codex)."
echo "Claude Code (MCP, absolute path): the plugin .mcp.json calls plain 'reelforge',"
echo "which a Finder/launchd-launched app may not resolve (it does not read ~/.zprofile"
echo "or inherit your shell PATH). Register the server with the absolute path instead:"
echo "  claude mcp add --scope user reelforge -- $EXPECTED_SQ mcp"
echo "(--scope user = global; without it the registration is local to one project.)"
echo "Note: the plugin ships its own .mcp.json server (plain 'reelforge'); dedup is by"
echo "command, not name, so both can connect (9 tools twice). If /mcp shows duplicates,"
echo "disable the plugin server there and keep this absolute-path registration."
echo "Note: inside a repo clone, the project .mcp.json / .codex/config.toml (plain 'reelforge') shadows this global absolute-path registration - open your own project, or fix PATH, if plain reelforge does not resolve in the GUI app."
echo "IMPORTANT: close and reopen Claude Code Desktop / Codex Desktop now so an"
echo "already-open app picks up the new PATH/registration - but reopening alone does"
echo "NOT guarantee a Finder-launched app sees ~/.zprofile; if plain 'reelforge' still"
echo "does not resolve inside the app, use the absolute-path MCP registration above"
echo "(Claude and Codex) or launch the app from a terminal where 'reelforge' resolves."
echo "Then open Claude Code Desktop or Codex Desktop and choose mode 1, 2 or 3."
if [ -n "$INCOMPLETE" ]; then
  echo ""
  echo "INCOMPLETE INSTALL - these items still need attention (if doctor failed above, the CLI is NOT fully working yet):$INCOMPLETE"
  exit 2
fi
