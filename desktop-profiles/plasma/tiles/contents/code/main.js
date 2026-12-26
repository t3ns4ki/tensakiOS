// SPDX-License-Identifier: GPL-3.0-or-later
function arrange() {
    const desktop=workspace.currentDesktop;
    for (const screen of workspace.screens) {
        const windows=workspace.windowList().filter(w=>w.normalWindow && w.resizeable &&
            !w.minimized && !w.fullScreen && !w.transient && w.output===screen &&
            w.desktops.includes(desktop) && (!w.activities.length || w.activities.includes(workspace.currentActivity)));
        if (!windows.length) continue;
        const area=workspace.clientArea(KWin.MaximizeArea,screen,desktop);
        const cols=Math.ceil(Math.sqrt(windows.length));
        const h=Math.floor(area.height/Math.ceil(windows.length/cols));
        windows.forEach((w,i)=>{
            const row=Math.floor(i/cols);
            const width=Math.floor(area.width/Math.min(cols,windows.length-row*cols));
            w.frameGeometry={x:area.x+i%cols*width+4,y:area.y+row*h+4,
                width:Math.max(1,width-8),height:Math.max(1,h-8)};
        });
    }
}
function observe(w) {
    w.minimizedChanged.connect(arrange);
    w.desktopsChanged.connect(arrange);
}
workspace.windowList().forEach(observe);
workspace.windowAdded.connect(w=>{observe(w);arrange();});
workspace.windowRemoved.connect(arrange);
workspace.currentDesktopChanged.connect(arrange);
arrange();
