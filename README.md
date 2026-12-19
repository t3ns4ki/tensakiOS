# tensakiOS

Публичный канал обновлений tensakiOS для x86_64. Проект основан на Arch Linux и использует модель rolling release.

**Канал готовится к запуску.** Публичных ISO и подписанных каналов сейчас нет. Настройка pacman станет доступна после выпуска первого проверенного комплекта.

## Обновления

- В [Releases](https://github.com/t3ns4ki/tensakiOS/releases) будут храниться отдельные версии Live ISO, их контрольные суммы и подписи.
- Приложение tensaki Update проверяет выпуски через GitHub и показывает доступные образы. Уведомления при входе включаются по желанию.
- Установленная система с подключённым каналом будет обновляться командой `sudo pacman -Syu`. Новая установка для этого не потребуется.
- Канал testing предназначен для предварительных выпусков. Канал stable предназначен для стабильных выпусков.

[Руководство по обновлениям](docs/GITHUB.md) · [Лицензия кода](LICENSE)

This repository hosts the update tooling for tensakiOS, an Arch-based rolling distribution. No installation images or production package channels are available yet. Check the signed release manifest against an independently verified signing key before using any future image.
