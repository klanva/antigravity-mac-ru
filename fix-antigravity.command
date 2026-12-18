#!/bin/bash
# Русская локализация интерфейса • 18.12.2026
cd "$(dirname "$0")" || exit 1

if ! command -v python3 >/dev/null 2>&1; then
  echo "✗ Не найден Python 3."
  echo "Установите инструменты командной строки Xcode командой xcode-select --install"
  read -r -p "Нажмите Enter для выхода. " _
  exit 1
fi

if ! command -v codesign >/dev/null 2>&1; then
  echo "✗ Не найден codesign. Установите инструменты командной строки Xcode."
  echo "    xcode-select --install"
  echo
  read -r -p "Нажмите Enter для выхода. " _
  exit 1
fi

while true; do
  clear
  echo "=================================================="
  echo "  Antigravity для macOS  •  1.1.0 RU"
  echo "=================================================="
  echo
  echo "  1) Основное меню на русском"
  echo "     Проверка, применение патча и восстановление"
  echo "     Antigravity 2.0, IDE, CLI и расширение VS Code"
  echo
  echo "  2) Резервный режим в оригинале"
  echo "     Проверка версии и обновлений, загрузка, код подтверждения"
  echo
  echo "  0) Выход"
  echo
  echo "  Перед началом прочитайте файл ПАМЯТКА.txt."
  echo
  read -r -p "Выберите режим [1]  " choice
  echo

  case "$choice" in
    2) (cd vendor && python3 main.py) ;;
    0) exit 0 ;;
    *) python3 patch_antigravity.py --menu ;;
  esac

  echo
  read -r -p "Нажмите Enter, чтобы вернуться в меню. " _
done
