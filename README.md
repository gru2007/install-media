# artemevOS install media

**[Скачать ISO](https://github.com/gru2007/install-media/releases/latest)** ·
[Основной репозиторий artemevOS](https://github.com/gru2007/artemevos) ·
[Инструкция по установке](https://github.com/gru2007/artemevos/blob/main/docs/install.md)

Самостоятельный установщик **artemevOS** на archiso. Репозиторий продолжает историю
форка [ChimeraOS/install-media](https://github.com/ChimeraOS/install-media);
нынешний профиль устанавливает artemevOS через **frzr**, а не ChimeraOS.
Лицензия исходного установщика сохранена в [LICENSE](LICENSE).

## Установка

1. Скачайте ISO и соответствующий `.sha256` из Releases, проверьте `sha256sum -c файл.iso.sha256`.
2. Запишите ISO на флешку через Fedora Media Writer, Ventoy или `dd`.
3. Загрузитесь в режиме **UEFI** с выключенным Secure Boot.
4. Выберите сеть, целевой диск, пароль пользователя и, при желании, GitHub-логин для импорта SSH-ключей.

**Выбранный диск стирается полностью.** Нужны диск от 60 ГиБ и процессор x86-64-v3
для установленной ОС. Пользователь по умолчанию — `ruslan`; пароль выбирается в мастере.
Для пропуска мастера добавьте `artemevos.noinstall` к параметрам загрузки.

Интерфейс и live-среда используют `ru_RU.UTF-8`, консоль — шрифт `cyr-sun16`.
Генерируются также английская локаль и русско-английская консольная раскладка `ru` (переключение Ctrl+Shift).
Настройки сети из live-среды переносятся в установленную ОС.

Большой образ из публичного GHCR скачивается по HTTP/1.1 с докачкой через HTTP Range
(до пяти попыток, токен обновляется перед каждой). SHA-256 проверяется до развёртывания
файловой системы. Остальные вызовы ORAS выполняются штатно.

Обычный ISO скачивает актуальный образ `ghcr.io/gru2007/artemevos:stable` во время
установки. Офлайн-ISO содержит образ системы; дальнейшие обновления по-прежнему идут из GHCR.

## Сборка

На Linux нужны Docker/Podman и достаточно места для archiso. Сборка ОС и её checkout не требуются:

```bash
git clone https://github.com/gru2007/install-media.git
cd install-media
./build-iso-docker.sh                            # сетевой ISO → output/
./build-iso-docker.sh /path/artemevos-2_SHA.img.tar.xz  # офлайн-ISO
ENGINE=podman ./build-iso-docker.sh
```

Сохраняйте исходное имя `.img.tar.xz`: frzr использует его для имени deployment.
Источник, канал и пользователь описаны в [installer.conf](installer.conf).
`IMAGE_REPO`, `DEFAULT_CHANNEL` и `OUTPUT_DIR` можно переопределить переменными окружения.
Инструменты frzr и ORAS собираются из закреплённых выпусков с проверкой SHA-256 в `pkgs/`.

GitHub Actions проверяет изменения и собирает ISO, а при push в `master` или ручном запуске
создаёт Release. Для офлайн-ISO запустите **Actions → Build artemevOS installer → Run workflow**:
включите `bundle_image` и укажите тег ОС (`stable`, `testing`, конкретную версию) или digest
`sha256:…`. Образ ОС должен быть общедоступен в GHCR.

## Проверки

```bash
python3 tests/test_installer.py
shellcheck -S error build-iso.sh build-iso-docker.sh artemevos/airootfs/root/install.sh artemevos/airootfs/usr/lib/artemevos-installer/oras tests/*.sh
```

Установка в отдельную QEMU VM на Linux (KVM, OVMF, bsdtar):

```bash
PHASE=install tests/qemu-install-test.sh output/artemevos-*.iso /tmp/artemevos-test
PHASE=boot tests/qemu-install-test.sh output/artemevos-*.iso /tmp/artemevos-test
# Из другого терминала:
tests/qemu-screenshot.sh /tmp/artemevos-test
```

До сборки положите тестовые публичные ключи в `tests/authorized_keys`, чтобы получить SSH-доступ
к установленной VM. Этот файл не коммитится. Опция `EAC=1` добавляет к VM TPM и Secure Boot OVMF
(нужен swtpm). Автоматическая установка предназначена только для тестового виртуального диска:
`artemevos.auto=/dev/vda`.

## Структура

- `artemevos/` — live-профиль, русский мастер установки и локаль.
- `installer.conf` — источник образа и параметры установленной системы.
- `pkgs/` — frzr и ORAS для live-среды.
- `build-iso.sh`, `build-iso-docker.sh` — сборка archiso.
- `tests/` — проверки и установка в QEMU.
- `.github/workflows/main.yml` — независимые сборки и Releases установщика.
