#!/usr/bin/env bash
# Install or update the orchestration workflow (shared /orchestrate and generate-image skills +
# worker subagents) into every supported runtime found on this machine: Claude Code, Codex, Antigravity CLI, OpenCode.
#
# One-line install / update (copy mode):
#   curl -fsSL https://raw.githubusercontent.com/NuttapongPun/orchestration-workflow/main/install.sh | bash
#
# From a clone (link mode: runtime files become symlinks into the clone, `git pull` updates them;
# Codex agent files are the exception and are always copied, since Codex rejects symlinked roles):
#   ./install.sh
#
# Link mode is chosen automatically only when this script is run as a file on disk that sits in a
# clone of this repo. Piped (`curl | bash`) or process-substituted (`bash <(curl ...)`) runs always
# use copy mode, whatever the current directory contains.
#
# Codex: besides the agent files, the installer adds a top-level `web_search = "live"` to
# ~/.codex/config.toml (creating the file if needed) unless a web_search setting is already there.
#
# Flags:  --yes                    replace existing installed files without asking
#         --copy                   force copy mode even when run from a clone
#         --link                   force link mode (the default when run from a clone; fails otherwise)
#         --opencode-stack=<name>  which OpenCode model stack to install (default: free).
#                                  <name> is a plain directory name under agents/opencode/
#                                  (no slash, no leading dot). The names there today are:
#                                  free, openai, openai-openrouter, claude, claude-openrouter, cheap-openrouter, google-openrouter
#         --uninstall  remove everything this script installed
set -euo pipefail

main() {

REPO_SLUG="NuttapongPun/orchestration-workflow"
TARBALL="https://github.com/$REPO_SLUG/archive/refs/heads/main.tar.gz"
CANON_DIR="$HOME/.agents/skills"                # canonical skill location (what the `skills` CLI uses)
SKILLS=(orchestrate generate-image)             # in-repo skills, installed together under $CANON_DIR/<name>

YES=0; MODE=""; UNINSTALL=0; OC_STACK="free"
for a in "$@"; do case "$a" in
  --yes|-y) YES=1;; --copy) MODE="copy";; --link) MODE="link";; --uninstall) UNINSTALL=1;;
  --opencode-stack=*) OC_STACK="${a#*=}";;
  *) echo "unknown flag: $a" >&2; exit 2;;
esac; done

# name | detect dir | agents dir | agents source subdir | skills dir ("" = runtime reads ~/.agents/skills itself)
# OpenCode's source subdir carries the chosen model stack; every stack is pre-generated under agents/opencode/.
RUNTIMES=(
  "Claude Code|$HOME/.claude|$HOME/.claude/agents|claude|$HOME/.claude/skills"
  "Codex|$HOME/.codex|$HOME/.codex/agents|codex|$HOME/.codex/skills"
  "Antigravity CLI|$HOME/.gemini/config|$HOME/.gemini/config/agents|antigravity|$HOME/.gemini/config/skills"
  "OpenCode|$HOME/.config/opencode|$HOME/.config/opencode/agents|opencode/$OC_STACK|"
)
# Workers this workflow no longer ships. An update deletes their installed files, under the same
# one confirmation as replacing the current ones, so the orchestrator cannot see a stale worker.
RETIRED=(review-hard)

say()  { printf '%s\n' "$*"; }
HAVE_TTY=0; ( : < /dev/tty ) 2>/dev/null && HAVE_TTY=1   # can we actually open the keyboard? (curl | bash still can)
ask()  { # ask "question" -> 0 yes / 1 no. Reads the keyboard even when piped through bash.
  [[ $YES -eq 1 ]] && return 0
  local reply
  if [[ $HAVE_TTY -eq 1 ]]; then read -r -p "$1 [y/N] " reply < /dev/tty; else reply="n"; say "$1 [y/N] n  (no terminal, pass --yes to accept)"; fi
  [[ "$reply" =~ ^[Yy]$ ]]
}
same_target() { [[ -L "$1" && "$(readlink "$1")" == "$2" ]]; }
points_to() { # 0 = $1 is a symlink that resolves to the same directory as $2 (the `skills` CLI
  [[ -L "$1" ]] || return 1   # writes relative links, so a literal comparison is not enough)
  local a b
  a="$(cd -P "$1" 2>/dev/null && pwd -P)" || return 1
  b="$(cd -P "$2" 2>/dev/null && pwd -P)" || return 1
  [[ -n "$a" && "$a" == "$b" ]]
}
# Codex (0.155) opens role files under ~/.codex/agents/ with O_NOFOLLOW at spawn time and rejects
# a symlink there ("agent type is currently not available"), so its agent files are always copied,
# even in link mode.
copy_only() { [[ "$1" == "codex" ]]; }

# ------------------------------------------------------------------ uninstall
if [[ $UNINSTALL -eq 1 ]]; then
  for rt in "${RUNTIMES[@]}"; do
    IFS='|' read -r name detect agents_dir src skills_dir <<<"$rt"
    # File names, not the source subdir: the OpenCode agents are removed whichever stack installed them.
    # Only OpenCode ships an orchestrate agent file, so leave any user-owned orchestrate.* in other runtimes alone.
    agents=(investigate easy-worker hard-worker review "${RETIRED[@]}")
    [[ "$src" == opencode/* ]] && agents+=(orchestrate)
    for w in "${agents[@]}"; do
      for ext in md toml; do f="$agents_dir/$w.$ext"; [[ -e "$f" || -L "$f" ]] && rm -f "$f" && say "removed $f"; done
    done
    for s in "${SKILLS[@]}"; do
      [[ -n "$skills_dir" && -L "$skills_dir/$s" ]] && rm -f "$skills_dir/$s" && say "removed $skills_dir/$s"
    done
  done
  for s in "${SKILLS[@]}"; do
    canon="$CANON_DIR/$s"
    [[ -e "$canon" || -L "$canon" ]] && rm -rf "$canon" && say "removed $canon"
  done
  say "Done. (Left in place in ~/.codex/config.toml: any [agents] max_depth and web_search lines.)"
  exit 0
fi

# ------------------------------------------------------------------ source: clone next to script, or download
# Link mode needs the directory of the script FILE, never the current directory. The path is
# INSTALL_SELF, taken at top level next to `main "$@"` (see the bottom of the file): under
# `curl | bash` it is empty, and under `bash <(curl ...)` it is a pipe (/dev/fd/N) that is not a
# regular file, so both have no clone and use copy mode.
is_clone() { # 0 = $1 is a checkout of this repo (no git needed)
  [[ -n "$1" && -f "$1/install.sh" && -f "$1/build.py" && -d "$1/agents" && -f "$1/skills/orchestrate/SKILL.md" ]]
}
script_clone_dir() { # prints the clone this script file sits in; 1 = not run from a file in a clone
  local p="$INSTALL_SELF" t n=0 d
  [[ -n "$p" && -f "$p" ]] || return 1
  while [[ -L "$p" && $n -lt 40 ]]; do   # ~/bin/install.sh -> clone/install.sh still counts
    t="$(readlink "$p")"; [[ "$t" == /* ]] || t="$(dirname "$p")/$t"; p="$t"; n=$((n + 1))
  done
  d="$(cd "$(dirname "$p")" 2>/dev/null && pwd)" || return 1
  is_clone "$d" || return 1
  printf '%s\n' "$d"
}
SCRIPT_DIR="$(script_clone_dir || true)"
if [[ -z "$MODE" ]]; then
  if [[ -n "$SCRIPT_DIR" ]]; then MODE="link"; else MODE="copy"
    is_clone "$PWD" && say "Note: $PWD is a clone, but this script was not run from a file in it, so copy mode is used. For link mode run ./install.sh there."
  fi
fi
if [[ "$MODE" == "link" ]]; then
  if [[ -z "$SCRIPT_DIR" ]]; then
    { say "--link needs this script run as a file inside a clone of $REPO_SLUG, e.g."
      say "  git clone https://github.com/$REPO_SLUG.git && ./orchestration-workflow/install.sh"
      say "Piped (curl | bash) or process-substituted (bash <(curl ...)) runs have no clone to link to; drop --link to install by copy."; } >&2
    exit 2
  fi
  SRC="$SCRIPT_DIR"
else
  TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
  say "Downloading $REPO_SLUG..."
  curl -fsSL "$TARBALL" | tar -xz -C "$TMP"
  SRC="$(find "$TMP" -maxdepth 1 -mindepth 1 -type d | head -1)"
fi
say "Mode: $MODE   Source: $SRC"
# A source from before a skill was added has no directory for it; install the rest.
SKILLS_AVAIL=()
for s in "${SKILLS[@]}"; do
  if [[ -f "$SRC/skills/$s/SKILL.md" ]]; then SKILLS_AVAIL+=("$s"); else say "WARNING: $SRC has no skills/$s; skipping that skill."; fi
done
[[ ${#SKILLS_AVAIL[@]} -gt 0 ]] || { say "ERROR: $SRC has no skills to install." >&2; exit 1; }

# ------------------------------------------------------------------ OpenCode stack
# The stack name is used as a path component, so it must be a plain directory name: not empty
# (which would resolve to agents/opencode/ itself and install the stack dirs as agent files),
# no slash (../codex would install another runtime's files), no leading dot. That also
# keeps the -d test below from being talked into anything outside agents/opencode/.
oc_stack_name_ok() { [[ -n "$1" && "$1" != */* && "$1" != .* ]]; }
if ! oc_stack_name_ok "$OC_STACK" || [[ ! -d "$SRC/agents/opencode/$OC_STACK" ]]; then
  OC_AVAIL=""
  for d in "$SRC/agents/opencode"/*/; do [[ -d "$d" ]] && OC_AVAIL+=" $(basename "$d")"; done
  { printf 'unknown OpenCode stack: %s\n' "$OC_STACK"
    if [[ -n "$OC_AVAIL" ]]; then printf 'available stacks:%s\n' "$OC_AVAIL"
    else printf 'no stacks found in %s (run python3 build.py in the clone)\n' "$SRC/agents/opencode"; fi; } >&2
  exit 2
fi

# ------------------------------------------------------------------ detect runtimes
FOUND=(); MISSING=()
for rt in "${RUNTIMES[@]}"; do IFS='|' read -r name detect _ _ _ <<<"$rt"; if [[ -d "$detect" ]]; then FOUND+=("$rt"); else MISSING+=("$name"); fi; done
[[ ${#FOUND[@]} -eq 0 ]] && { say "No supported runtime found (Claude Code, Codex, Antigravity CLI, OpenCode). Nothing to do."; exit 1; }
say "Runtimes found: $(for rt in "${FOUND[@]}"; do IFS='|' read -r n _ <<<"$rt"; printf '%s; ' "$n"; done)"
[[ ${#MISSING[@]} -gt 0 ]] && say "Not installed (skipped): ${MISSING[*]}"

# ------------------------------------------------------------------ existing installed files -> ask once
EXISTING=()
for rt in "${FOUND[@]}"; do
  IFS='|' read -r name detect agents_dir src skills_dir <<<"$rt"
  for f in "$SRC/agents/$src"/*; do
    dest="$agents_dir/$(basename "$f")"
    [[ -e "$dest" || -L "$dest" ]] || continue
    # A symlinked copy-only (Codex) destination has to be converted to a real file, which is
    # destructive, so it counts as "differs" and goes through the same confirmation.
    if [[ "$MODE" == "link" ]] && ! copy_only "$src"; then same_target "$dest" "$f" && continue
    else [[ ! -L "$dest" ]] && cmp -s "$f" "$dest" && continue; fi
    EXISTING+=("$dest")
  done
  for w in "${RETIRED[@]}"; do
    for ext in md toml; do f="$agents_dir/$w.$ext"; [[ -e "$f" || -L "$f" ]] && EXISTING+=("$f"); done
  done
done
# The canonical skill directories and the per-runtime pointers to them are replaced in place, so
# anything already there that is not what we would place joins the same one confirmation.
skill_differs() { # skill_differs <name>: 0 = installed and differs from what we would place; 1 = absent or identical
  local canon="$CANON_DIR/$1"
  [[ -e "$canon" || -L "$canon" ]] || return 1
  if [[ "$MODE" == "link" ]]; then
    same_target "$canon" "$SRC/skills/$1" && return 1
  else
    [[ ! -L "$canon" ]] && diff -qr "$SRC/skills/$1" "$canon" >/dev/null 2>&1 && return 1
  fi
  return 0
}
CANON_DIFFERS=""; SKILL_DIFFERS=0   # CANON_DIFFERS: " name " for each skill whose canonical copy differs
for s in "${SKILLS_AVAIL[@]}"; do
  if skill_differs "$s"; then CANON_DIFFERS+=" $s "; SKILL_DIFFERS=1; EXISTING+=("$CANON_DIR/$s"); fi
done
for rt in "${FOUND[@]}"; do
  IFS='|' read -r name detect agents_dir src skills_dir <<<"$rt"
  [[ -n "$skills_dir" ]] || continue          # OpenCode reads ~/.agents/skills itself; no pointer
  for s in "${SKILLS_AVAIL[@]}"; do
    link="$skills_dir/$s"
    [[ -e "$link" || -L "$link" ]] || continue  # absent: placed silently below
    if same_target "$link" "$CANON_DIR/$s" || points_to "$link" "$CANON_DIR/$s"; then continue; fi
    SKILL_DIFFERS=1; EXISTING+=("$link")
  done
done

REPLACE=1
if [[ ${#EXISTING[@]} -gt 0 ]]; then
  subject="Worker agents"; subject_lc="worker agents"
  if [[ $SKILL_DIFFERS -eq 1 ]]; then subject="Installed files"; subject_lc="installed files"; fi
  say "$subject already exist and differ from this version (${#EXISTING[@]} files), e.g. ${EXISTING[0]}"
  if ask "Replace them with the new version (update)?"; then REPLACE=1; else REPLACE=0; say "Keeping existing $subject_lc."; fi
fi
# Declined skill paths: the `skills` CLI relinks every runtime's skills dir itself, so it must not
# run when the user kept one of those.
SKILL_KEEP=0
if [[ $SKILL_DIFFERS -eq 1 && $REPLACE -eq 0 ]]; then SKILL_KEEP=1; fi

place() { # place <src> <dest> [copyonly]   (link or copy depending on MODE; respects REPLACE)
  local s="$1" d="$2" copyonly="${3:-0}"
  if [[ -e "$d" || -L "$d" ]]; then
    if [[ "$copyonly" -eq 1 && -L "$d" ]]; then
      # A symlinked Codex role can never work, but converting it destroys the link, so it
      # needs the same consent as any other replacement.
      if [[ $REPLACE -eq 1 ]]; then
        rm -f "$d"; mkdir -p "$(dirname "$d")"; cp -R "$s" "$d"; say "  replaced symlink $d"
      else
        say "  WARNING: kept symlink $d - Codex cannot load a symlinked role file; re-run with --yes to convert it to a real file."
      fi
      return 0
    fi
    if [[ "$MODE" == "link" && "$copyonly" -ne 1 ]]; then same_target "$d" "$s" && return 0
    else [[ ! -L "$d" ]] && cmp -s "$s" "$d" && return 0; fi
    [[ $REPLACE -eq 1 ]] || return 0
    rm -rf "$d"
  fi
  mkdir -p "$(dirname "$d")"
  if [[ "$MODE" == "link" && "$copyonly" -ne 1 ]]; then ln -s "$s" "$d"; else cp -R "$s" "$d"; fi
  say "  installed $d"
}

# ------------------------------------------------------------------ skill
say "Skill:"
HAVE_NPX=0; command -v npx >/dev/null 2>&1 && HAVE_NPX=1
# One skills CLI call installs every skill. The CLI skips a name GitHub main does not have and
# installs the rest; each skill it did not produce falls back to a direct copy below.
CLI_RAN=0; CLI_OK=0
if [[ "$MODE" == "copy" && $SKILL_KEEP -eq 0 && $HAVE_NPX -eq 1 ]]; then
  say "  skills CLI available (npx). Installing the skills through it so 'npx skills update' can refresh them."
  CLI_RAN=1
  yflag=""; [[ $YES -eq 1 ]] && yflag="-y"
  if [[ $HAVE_TTY -eq 1 ]]; then npx -y skills add "$REPO_SLUG" --global --skill "${SKILLS_AVAIL[@]}" $yflag < /dev/tty && CLI_OK=1 || true
  else npx -y skills add "$REPO_SLUG" --global --skill "${SKILLS_AVAIL[@]}" -y < /dev/null && CLI_OK=1 || true; fi
fi
for s in "${SKILLS_AVAIL[@]}"; do
  canon="$CANON_DIR/$s"
  if [[ "$CANON_DIFFERS" == *" $s "* && $REPLACE -eq 0 ]]; then
    say "  kept existing $canon (not replaced)."
    continue
  fi
  SKILL_VIA_CLI=0
  if [[ "$MODE" == "copy" && $SKILL_KEEP -eq 1 && $HAVE_NPX -eq 1 ]]; then
    say "  skipping the skills CLI: it would relink the skill dirs you chose to keep. Copying $canon directly. Re-run with --yes to let the skills CLI manage it."
  elif [[ $CLI_RAN -eq 1 ]]; then
    if [[ $CLI_OK -eq 1 && -d "$canon" ]]; then SKILL_VIA_CLI=1
    else say "  skills CLI install did not produce $canon; falling back to a direct copy."; fi
  fi
  if [[ $SKILL_VIA_CLI -eq 0 ]]; then
    if [[ "$MODE" == "link" ]]; then
      same_target "$canon" "$SRC/skills/$s" || { rm -rf "$canon"; mkdir -p "$(dirname "$canon")"; ln -s "$SRC/skills/$s" "$canon"; say "  linked $canon"; }
      # The skills CLI's lock (~/.agents/.skill-lock.json) may still list the skill from an earlier
      # copy install; the lock is left alone, so say what `npx skills update` would do to this link.
      say "  note: linked to the clone, not managed by the skills CLI. If 'npx skills' installed $s before,"
      say "        'npx skills update' will replace this link with a copy of GitHub main. Re-run with --copy for the CLI-managed copy."
    else
      rm -rf "$canon"; mkdir -p "$(dirname "$canon")"; cp -R "$SRC/skills/$s" "$canon"; say "  copied to $canon"
    fi
  fi
done

# ------------------------------------------------------------------ per-runtime
for rt in "${FOUND[@]}"; do
  IFS='|' read -r name detect agents_dir src skills_dir <<<"$rt"
  if [[ "$src" == opencode/* ]]; then say "$name (stack: ${src#opencode/}):"; else say "$name:"; fi
  co=0; copy_only "$src" && co=1
  for f in "$SRC/agents/$src"/*; do place "$f" "$agents_dir/$(basename "$f")" "$co"; done
  for w in "${RETIRED[@]}"; do
    for ext in md toml; do
      f="$agents_dir/$w.$ext"; [[ -e "$f" || -L "$f" ]] || continue
      if [[ $REPLACE -eq 1 ]]; then rm -f "$f"; say "  removed retired worker $f"; else say "  kept retired worker $f (not replaced)."; fi
    done
  done
  if [[ -n "$skills_dir" ]]; then
    for s in "${SKILLS_AVAIL[@]}"; do
      link="$skills_dir/$s"; canon="$CANON_DIR/$s"
      if same_target "$link" "$canon" || points_to "$link" "$canon"; then :
      elif [[ ( -e "$link" || -L "$link" ) && $REPLACE -eq 0 ]]; then say "  kept existing $link (not replaced)."
      else rm -rf "$link"; mkdir -p "$skills_dir"; ln -s "$canon" "$link"; say "  linked $link -> $canon"; fi
    done
  fi
  if [[ "$src" == "codex" ]]; then
    cfg="$HOME/.codex/config.toml"
    # Live web search is a session setting in Codex (agent role files cannot set it), so it goes in
    # config.toml as a TOP-LEVEL key: prepended, because appended text would land inside the last
    # [table]. Any existing web_search setting, at any level and in any form (top-level, a profile,
    # the older [tools] web_search), is the user's choice and is left alone. Runs before the
    # max_depth step so a freshly created file gets [agents] in the same run (idempotent re-runs).
    # A config.toml may start with a UTF-8 BOM. Codex accepts it only as the very first bytes, so the
    # new line goes after it, and the pattern checks allow it at the start of line 1.
    # Every write is a condition or ends in `||`, so a read-only or immutable config (e.g. a
    # home-manager symlink into the Nix store) prints a NOTE instead of aborting under set -e.
    BOM=$'\xEF\xBB\xBF'
    ws_note="# added by orchestration-workflow install.sh: live web search for Codex sessions"
    ws_manual="add web_search = \"live\" at the top yourself for live web search"
    # A web_search setting key, assigned bare or dotted (tools.web_search, profiles.x.web_search),
    # optionally quoted, or the legacy web_search_request / web_search_cached (Codex maps
    # web_search_cached = true to cached mode when web_search is unset); also inside an inline
    # table. Mentions in table names ([mcp_servers.web_search]), other longer keys or values do not count.
    ws_key="[\"']?web_search(_request|_cached)?[\"']?[[:space:]]*="
    ws_re="^(${BOM})?[[:space:]]*([A-Za-z0-9_.\"'-]+\.)?${ws_key}|[{,][[:space:]]*${ws_key}"
    if [[ ! -e "$cfg" && ! -L "$cfg" ]]; then
      if mkdir -p "$(dirname "$cfg")" 2>/dev/null && { printf '%s\nweb_search = "live"\n' "$ws_note" > "$cfg"; } 2>/dev/null; then
        say "  created $cfg with web_search = \"live\""
      else say "  NOTE: could not create $cfg; $ws_manual"; fi
    elif [[ ! -f "$cfg" || ! -r "$cfg" ]]; then
      say "  NOTE: $cfg is not a readable regular file; $ws_manual"
    elif grep -Eq "$ws_re" "$cfg"; then
      say "  web_search already set in $cfg; left unchanged"
    elif [[ ! -w "$cfg" ]]; then
      say "  NOTE: $cfg is read-only; $ws_manual"
    else
      ws_tmp="$(mktemp 2>/dev/null)" || ws_tmp=""
      # ws_from is a byte offset for tail -c: ${#ws_bom} would count characters, not bytes, in a UTF-8 locale.
      ws_bom=""; ws_from=1; [[ "$(head -c 3 "$cfg")" == "$BOM" ]] && { ws_bom="$BOM"; ws_from=4; }
      # Written back through `cat >` so a symlinked config.toml stays a symlink and keeps its mode.
      if [[ -n "$ws_tmp" ]] \
        && { printf '%s%s\nweb_search = "live"\n\n' "$ws_bom" "$ws_note"; tail -c +"$ws_from" "$cfg"; } > "$ws_tmp" 2>/dev/null \
        && { cat "$ws_tmp" > "$cfg"; } 2>/dev/null; then
        say "  added top-level web_search = \"live\" to $cfg"
      else say "  NOTE: could not write $cfg; $ws_manual"; fi
      [[ -z "$ws_tmp" ]] || rm -f "$ws_tmp"
    fi
    if [[ -f "$cfg" ]] && ! grep -Eq "^(${BOM})?[[:space:]]*\[agents\]" "$cfg"; then
      if { printf '\n[agents]\nmax_depth = 1\n' >> "$cfg"; } 2>/dev/null; then say "  appended [agents] max_depth = 1 to $cfg"
      else say "  NOTE: could not write $cfg; add '[agents]' with 'max_depth = 1' yourself to stop workers spawning workers"; fi
    elif [[ -f "$cfg" ]] && ! grep -Eq "^(${BOM})?[[:space:]]*max_depth[[:space:]]*=" "$cfg"; then say "  NOTE: [agents] exists in $cfg without max_depth; add 'max_depth = 1' to stop workers spawning workers"; fi
  fi
done

cat <<EOF

Done. Start a FRESH session and run /orchestrate (OpenCode: select the 'orchestrate' primary agent).

Run the orchestrator on the strongest model you have. Suggested:
  Claude Code      /model -> Fable 5.2 (medium effort)
  Codex            /model -> GPT-6.2 Sol (medium reasoning effort)
  Antigravity CLI  start on a strong model, e.g. Gemini 4 Neon (hard-worker and review inherit it)
  OpenCode         the 'orchestrate' primary agent pins its model in agents/opencode/$OC_STACK/orchestrate.md
                   (installed stack: $OC_STACK; re-run with --opencode-stack=<name> to switch)

Update later: re-run this command$( [[ "$MODE" == "link" ]] && printf ', or git pull in the clone' ).
EOF
}

# The script's own path, for link mode. It is read here at top level because inside a function
# bash 5.2 reports BASH_SOURCE[0] as "main" for a piped script, which a stray file named `main`
# would pass as a regular file. It must also equal $0: both are the script path when it is run as a
# file, but piped runs have $0 = "bash" and an empty top-level BASH_SOURCE[0].
INSTALL_SELF="${BASH_SOURCE[0]:-}"; [[ "$INSTALL_SELF" == "$0" ]] || INSTALL_SELF=""

# Everything above is parsed before this line runs, so `curl | bash` cannot be cut short by a child reading stdin.
main "$@"
