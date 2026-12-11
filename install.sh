#!/bin/bash
# Установка навыков AIRL. Запуск: bash install.sh
set -e

SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/.claude/skills"

mkdir -p "$DEST"
# Каждый навык ставится заново целиком: старая папка удаляется, чтобы в ней не остались
# файлы прежней версии или одноимённого навыка из другого набора.
for dir in "$SRC"/skills/*/; do
  name="$(basename "$dir")"
  rm -rf "${DEST:?}/$name"
  cp -R "$SRC/skills/$name" "$DEST/"
done
find "$DEST" -path "*/airl-*/scripts/*" -type f -exec chmod +x {} + 2>/dev/null || true

NAMES=$(ls "$SRC/skills" | tr '\n' ' ')

echo ""
echo "Готово. Установлены навыки: $NAMES"
echo "Папка: $DEST"
echo ""
echo "Осталось два шага:"
echo "  1. В VS Code нажмите Cmd+Shift+P, выберите Developer: Reload Window"
echo "  2. В панели Claude наберите /airl-spec"
echo ""
