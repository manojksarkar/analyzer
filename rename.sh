#!/usr/bin/env bash
# Rebuild the AIthon commits under another name and email. Everything else stays as it is: each commit's
# files, message and dates. Only the author and committer change.
#
#   bash rename.sh "Your Name" "you@company.com"                 # aithon.bundle beside this script -> ./aithon
#   bash rename.sh "Your Name" "you@company.com" BUNDLE TARGET   # another bundle or target folder
#
# Then, in TARGET: git remote add origin <internal repository URL> && git push -u origin main
set -euo pipefail

if [ $# -lt 2 ]; then
  echo "usage: bash rename.sh NAME EMAIL [BUNDLE] [TARGET]" >&2
  exit 2
fi
name="$1"
email="$2"
bundle="${3:-$(dirname "$0")/aithon.bundle}"
target="${4:-aithon}"

if [ -e "$target" ]; then
  echo "$target already exists; give another TARGET" >&2
  exit 2
fi

git clone -q --branch aithon/main "$bundle" "$target"
cd "$target"
git remote remove origin

if [ -n "$(git rev-list --merges HEAD)" ]; then
  echo "the history has merges; this script rebuilds only a straight line of commits" >&2
  exit 1
fi

old_tip=$(git rev-parse HEAD)
parent=""
# One line per commit, oldest first: commit, tree, author date and zone, committer date and zone.
while read -r commit tree a_time a_zone c_time c_zone <&3; do
  parents=()
  [ -n "$parent" ] && parents=(-p "$parent")
  parent=$(git cat-file commit "$commit" | sed '1,/^$/d' |
    GIT_AUTHOR_NAME="$name" GIT_AUTHOR_EMAIL="$email" GIT_AUTHOR_DATE="$a_time $a_zone" \
    GIT_COMMITTER_NAME="$name" GIT_COMMITTER_EMAIL="$email" GIT_COMMITTER_DATE="$c_time $c_zone" \
    git commit-tree "$tree" "${parents[@]}")
done 3< <(git log --reverse --format='%H %T %ad %cd' --date=raw HEAD)

git checkout -q -b main "$parent"
git branch -q -D aithon/main
git config user.name "$name"
git config user.email "$email"

# Proof: every commit has the same files (tree), dates and message as before; only the name and email changed.
proof='%T %ad %cd%n%B'
if [ "$(git log --format="$proof" --date=raw "$old_tip")" != "$(git log --format="$proof" --date=raw HEAD)" ]; then
  echo "the rebuilt commits differ from the originals; nothing to push" >&2
  exit 1
fi
git reflog expire --expire=now --all
git gc -q --prune=now

echo "done: $(git rev-list --count HEAD) commits on branch main in $target, by:"
git log --format='%an <%ae>' | sort | uniq -c
