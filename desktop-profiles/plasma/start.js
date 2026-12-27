// Run once per user, leaving Kickoff, other panels and pinned applications intact.
(function () {
    const url = 'file:///usr/share/applications/tensaki-start.desktop';
    const list = panels();
    if (!list.length) return 'pending';
    for (const panel of list) {
        for (const item of panel.widgets()) {
            if (item.type !== 'org.kde.plasma.icon') continue;
            item.currentConfigGroup = ['General'];
            if (item.readConfig('url', '') === url) return 'installed';
        }
    }
    const panel = list.find(p => p.location === 'bottom') || list[0];
    const item = panel.addWidget('org.kde.plasma.icon');
    if (!item) return 'pending';
    item.currentConfigGroup = ['General'];
    item.writeConfig('url', url);
    return 'installed';
})();
