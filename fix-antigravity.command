#!/bin/bash
# Русская локализация интерфейса • 18.12.2026
cd "$(dirname "$0")" || exit 1

if ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 8))' 2>/dev/null; then
  dir="$HOME/Library/Logs/Antigravity-Mac-RU"
  if mkdir -p "$dir" && f=$(mktemp "$dir/start.XXXXXXXX"); then
    echo "$(date) • Нужен работающий Python 3.8 или новее." > "$f"
    echo "Журнал  $f"
  fi
  echo "✗ Нужен работающий Python 3.8 или новее."
  echo "Установите инструменты командной строки Xcode командой xcode-select --install"
  read -r -p "Нажмите Enter для выхода. " _
  exit 1
fi

while true; do
  echo
  echo "=================================================="
  echo "  Antigravity для macOS  •  1.1.0 RU.2"
  echo "=================================================="
  echo
  echo "  1) Основное меню на русском"
  echo "     Проверка, применение патча и восстановление"
  echo "     Antigravity 2.0, IDE, CLI и расширение VS Code"
  echo
  echo "  2) Резервный режим в оригинале"
  echo "     Проверка версии и обновлений, загрузка, код подтверждения"
  echo
  echo "  3) Только диагностика Antigravity и журнал"
  echo "  0) Выход"
  echo
  echo "  Перед началом прочитайте файл ПАМЯТКА.txt."
  echo
  read -r -p "Выберите режим [1]  " choice || exit 0
  echo

  case "$choice" in
    2) (cd vendor && python3 main.py) ;;
    3) python3 patch_antigravity.py --check --reveal ;;
    0) exit 0 ;;
    1|"") python3 patch_antigravity.py --menu ;;
    *) echo "Выберите 0, 1, 2 или 3." ;;
  esac

  echo
  read -r -p "Нажмите Enter, чтобы вернуться в меню. " _
done
