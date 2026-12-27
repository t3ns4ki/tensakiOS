// SPDX-License-Identifier: GPL-3.0-or-later
export function sheet(c, duration) {
    const depth = duration ? '0 6px 18px rgba(15,10,35,0.16)' : 'none';
    return `
#panel { background-color: ${c.panel}; color: ${c.ink}; height: 40px; font-weight: 600; font-family: Rubik, Cantarell, sans-serif; }
#panel .panel-button { color: ${c.ink}; margin: 4px 3px; border-radius: 18px; }
#panel .panel-button:hover, #panel .panel-button:active { background-color: ${c.card}; }
#panel .clock, .tensaki-island { background-color: ${c.card}; color: ${c.secondary}; border-radius: 18px; padding: 4px 13px; }
#panel .tensaki-home { background-color: ${c.primary}; border-radius: 10px 22px 22px 10px; padding: 0 18px; }
.tensaki-shelf { background-color: ${c.panel}; border: 1px solid ${c.edge}; border-radius: 30px; padding: 7px; spacing: 4px; box-shadow: ${depth}; }
.tensaki-favorite { border-radius: 20px; padding: 4px; border-bottom: 3px solid transparent; transition-duration: ${duration}ms; }
.tensaki-favorite:running { border-bottom-color: ${c.accent}; }
.tensaki-favorite:active, .tensaki-favorite:hover { background-color: ${c.card}; border-radius: 13px; }
.tensaki-grid { background-color: ${c.primary}; color: ${c.base}; border-radius: 50px; }
.tensaki-favorite.tensaki-grid:hover { background-color: ${c.accent}; }
.popup-menu-content, .quick-settings, .quick-toggle-menu, .message-list, .datemenu-today-button,
.notification-banner, .message, .calendar, .quick-settings-grid, .quick-settings-system-item,
.world-clocks-button, .weather-button, .events-button {
    background-color: ${c.surface}; color: ${c.ink}; border-radius: 26px; }
.popup-menu-item:focus, .popup-menu-item:hover, .calendar .calendar-day:hover,
.quick-settings .icon-button, .quick-toggle.button, .quick-menu-toggle .quick-toggle,
.quick-menu-toggle .quick-toggle-arrow, .message, .notification-banner {
    background-color: ${c.card}; color: ${c.ink}; }
.quick-toggle.button, .quick-menu-toggle .quick-toggle, .quick-menu-toggle .quick-toggle-arrow {
    min-height: 46px; border-radius: 20px; font-weight: 600; transition-duration: ${duration}ms; }
.quick-menu-toggle .quick-toggle { border-radius: 20px 6px 6px 20px; }
.quick-menu-toggle .quick-toggle-arrow { border-radius: 6px 20px 20px 6px; }
.quick-toggle.button:checked, .quick-menu-toggle .quick-toggle:checked, .calendar .calendar-today,
.quick-settings .icon-button:checked { color: ${c.base}; background-color: ${c.primary}; border-radius: 14px; }
.quick-toggle.button:hover, .quick-menu-toggle .quick-toggle:hover, .quick-settings .icon-button:hover,
.message:hover { background-color: ${c.highlight}; color: ${c.ink}; }
.slider { -barlevel-height: 12px; -barlevel-background-color: ${c.card};
    -barlevel-active-background-color: ${c.secondary}; -slider-handle-radius: 9px; color: ${c.accent}; }
.message-title, .calendar .calendar-month-label, .datemenu-today-button .date-label {
    color: ${c.secondary}; font-weight: 700; }
.message-body, .calendar .calendar-day-base, .message-source-title { color: ${c.ink}; }
.calendar .calendar-month-label, .calendar .calendar-change-month, .calendar .calendar-day-base { background-color: ${c.card}; color: ${c.ink}; }
.calendar .calendar-day-base.calendar-today { background-color: ${c.accent}; color: ${c.base}; }
.message-list .message { border-radius: 9px 24px 24px 24px; }
#overviewGroup {
    background-color: ${c.sky}; background-gradient-direction: vertical;
    background-gradient-start: ${c.sky}; background-gradient-end: ${c.dusk}; color: #f6f2ff;
}
#overviewGroup .overview-tile, #overviewGroup .overview-icon, #overviewGroup .app-well-app,
#overviewGroup .icon-grid, #overviewGroup .app-grid { color: #f6f2ff; font-weight: 500; }
#overviewGroup .search-entry, #overviewGroup .dash-background {
    color: #f6f2ff; background-color: #39394e; border: 1px solid #666579;
}
#overviewGroup .search-entry:focus { border-color: #c4b8f1; }
#overviewGroup .overview-tile:hover .overview-icon { background-color: #46435d; color: #ffffff; }
.dash-background, .workspace-thumbnail-indicator, .app-folder-dialog, .search-entry {
    background-color: ${c.surface}; color: ${c.ink}; border-radius: 28px; }
.workspace-thumbnail-indicator { background-color: transparent; border: 3px solid ${c.accent}; }
.overview-icon, .app-well-app .overview-icon { border-radius: 24px; transition-duration: ${duration}ms; }
.app-well-app:hover .overview-icon, .show-apps:hover .overview-icon { background-color: #46435d; color: #ffffff; }
`;
}
