# Авторство и условия распространения

Исходный код интеграции tensakiOS распространяется под GPL-3.0-or-later, если в самом файле не указано иное. Авторские права на присланный логотип, словесный знак и исходные изображения сохраняются за их правообладателями. Права на использование этих материалов в публичном релизе нужно подтвердить отдельно.

| Компонент | Источник и лицензирование |
|---|---|
| Arch Linux, пакеты и загрузчики | [Arch Linux](https://archlinux.org/), лицензии индивидуальных пакетов и /usr/share/licenses. Состав Live в out/Live-pkglist.x86_64.txt |
| Calamares | [Calamares](https://github.com/calamares/calamares/tree/v3.3.14), файлы LICENSES, AUTHORS и заголовки исходников. Собственный модуль находится в installer/module |
| Caelestia Shell и CLI | [Shell](https://github.com/caelestia-dots/shell) и [CLI](https://github.com/caelestia-dots/cli) под GPL-3.0. Оригинальные компоненты устанавливаются в собственные каталоги |
| Quickshell | [Quickshell](https://git.outfoxxed.me/quickshell/quickshell), LGPL-3.0, см. LICENSE и LICENSE-GPL |
| M3Shapes | [soramanew/m3shapes](https://github.com/soramanew/m3shapes), Apache-2.0. Копия библиотеки в themes/m3shapes с оригинальной лицензией |
| libcava и MaterialYouColor | [libcava](https://github.com/LukashonakV/cava) и [MaterialYouColor](https://github.com/T-Dynamos/materialyoucolor-python), MIT |
| Rubik | [Google Fonts](https://github.com/googlefonts/rubik), SIL OFL. В пакет включены OFL.txt, AUTHORS.txt и CONTRIBUTORS.txt |
| Fastfetch и HyFetch | [Fastfetch](https://github.com/fastfetch-cli/fastfetch), [HyFetch](https://github.com/hykilpikonna/hyfetch). Для включённого Neowofetch сохранена лицензия MIT в upstream/hyfetch/vendor/LICENSE.md |

Точные загрузки внешних компонентов закреплены хешами в scripts/sources.lock. Перед публичным распространением нужно подготовить соответствующие исходные тексты распространяемых бинарников, изменения и уведомления об авторстве согласно каждой лицензии. Список ссылок сам по себе эту подготовку не заменяет.
