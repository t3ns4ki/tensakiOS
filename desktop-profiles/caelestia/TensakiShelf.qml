// SPDX-License-Identifier: GPL-3.0-or-later
// Loaded inside Caelestia Shell. Uses the compositor's own window handles.
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import Quickshell.Io
import Quickshell.Widgets
import Quickshell.Wayland
import Caelestia.Config
import Caelestia.Services
import qs.services
import "Morph.js" as Morph

Scope {
    id: shelf
    readonly property bool ru: Qt.locale().name.startsWith("ru")
    readonly property var palette: Colours.palette
    readonly property color surface: palette.m3surfaceContainerHigh
    readonly property color ink: palette.m3onSurface
    readonly property color accent: palette.m3primaryContainer
    function foreground(bg: color): color {
        function linear(x) {return x<=0.04045 ? x/12.92 : Math.pow((x+0.055)/1.055,2.4)}
        return .2126*linear(bg.r)+.7152*linear(bg.g)+.0722*linear(bg.b)>.179 ? "#000000" : "#ffffff"
    }
    readonly property color selectionInk: foreground(accent)
    readonly property int speed: Math.round(195 * GlobalConfig.appearance.anim.durations.scale)
    readonly property var pinned: GlobalConfig.launcher.favouriteApps
    // DesktopEntries replaces objects when XDG shortcuts are atomically updated.
    // Re-resolve pinned entries as well as running windows on model changes.
    readonly property var applications: DesktopEntries.applications.values
    function lookup(id) {return applications.find(a=>a && a.id.toLowerCase()===id.toLowerCase()) || DesktopEntries.byId(id)}
    readonly property var windows: ToplevelManager.toplevels.values.filter(w => w && !w.parent)
    property bool open: false
    property var menuEntry: null
    property var selected: null
    property bool menu: false
    property bool held: true
    property int requestedSize: 52
    FileView {
        path:(Quickshell.env("XDG_CONFIG_HOME") || Quickshell.env("HOME")+"/.config")+"/tensakios/settings.json"
        watchChanges:true
        printErrors:false
        onFileChanged:reload()
        onLoaded:{
            try {shelf.requestedSize=Math.max(40,Math.min(64,Number(JSON.parse(text()).dock)||52))}
            catch(e){shelf.requestedSize=52}
        }
    }
    readonly property int unit: Math.min(requestedSize,Math.max(36,Math.floor((screenWidth-60)/(1+dockRows.length))))
    readonly property var monitor: dock.screen ? Hypr.monitorFor(dock.screen) : null
    readonly property bool overlap: {
        const clients=monitor?.activeWorkspace?.toplevels.values ?? []
        const bottom=(dock.screen?.y ?? 0)+(dock.screen?.height ?? 0)
        const left=(dock.screen?.x ?? 0)+(screenWidth-dock.width)/2
        return clients.some(client=>{
            const w=client?.lastIpcObject
            if (!w || w.hidden || !w.mapped) return false
            if (w.fullscreen) return true
            return w.at[1]+w.size[1]>bottom-unit-31 && w.at[0]<left+dock.width && w.at[0]+w.size[0]>left
        })
    }
    readonly property int screenWidth: dock.screen ? dock.screen.width : 1280
    function tr2(ru,en) { return shelf.ru ? ru : en }
    function entry(win) {
        if (!win?.appId) return null
        const id=win.appId.replace(/^org\.tensakios\./,"tensaki-")
        return shelf.lookup(id) || DesktopEntries.heuristicLookup(win.appId)
    }
    component AppIcon: Item {
        id: glyph
        required property var app
        property string desktopId: app?.id || ""
        required property color backing
        required property int size
        width:size; height:size
        readonly property color ink: shelf.foreground(backing)
        readonly property bool files: /^(thunar|org\.gnome\.nautilus)$/i.test(desktopId)
        readonly property string path: {
            if (files) return ""
            const name = app?.icon || ""
            if (["tensakios","tensakios-light","tensakios-dark"].includes(name) ||
                /^tensaki-(welcome|settings|software|update|about|recovery|launchpad)$/.test(desktopId))
                return "file:///usr/share/tensakios/symbol-"+(ink.r>.5?"white":"black")+"-128.png"
            if (name.startsWith("/"))return "file://"+name
            const options = /thunar|nautilus/i.test(desktopId) ? ["folder",name,"system-file-manager"] : [name]
            const id = (app?.id || "").toLowerCase()
            if (id.includes("nm-connection")||id.includes("network"))
                options.push("network-wired","preferences-system-network")
            if (id.includes("hwloc")||id.includes("lstopo"))
                options.push("computer","preferences-desktop-display")
            for (const candidate of options) {
                if (!candidate) continue
                const found=Quickshell.iconPath(candidate,true)
                if (found)return found
            }
            return ""
        }
        IconImage {
            id: artwork
            anchors.centerIn:parent
            source:glyph.path
            implicitSize:glyph.size
            visible:status===Image.Ready
        }
        Rectangle {
            anchors.fill:parent; anchors.margins:2
            visible:glyph.files
            radius:width*.19
            color:glyph.ink.r>.5 ? "#89bbff" : "#295aab"
            Rectangle {
                width:parent.width*.46;height:parent.height*.28;radius:height*.42
                anchors.left:parent.left;anchors.leftMargin:parent.width*.12
                y:parent.height*.23;color:glyph.ink.r>.5 ? "#133558" : "#ffffff"
            }
            Rectangle {
                width:parent.width*.76;height:parent.height*.45;radius:height*.24
                anchors.horizontalCenter:parent.horizontalCenter
                y:parent.height*.34;color:glyph.ink.r>.5 ? "#133558" : "#ffffff"
            }
        }
        Rectangle {
            anchors.fill:parent; anchors.margins:2
            visible:!glyph.files && !artwork.visible
            radius:width*.34
            color:Qt.rgba(glyph.ink.r,glyph.ink.g,glyph.ink.b,.12)
            Text {
                anchors.centerIn:parent
                text:(glyph.app?.name || "·").slice(0,1)
                textFormat:Text.PlainText
                font.pixelSize:Math.max(12,glyph.size*.54);font.bold:true
                color:glyph.ink
            }
        }
    }
    function pinnedId(id) { return shelf.pinned.includes(id) }
    function pin(app) {
        if (!app) return
        const p = shelf.pinned
        GlobalConfig.launcher.favouriteApps = p.includes(app.id) ? p.filter(id=>id!==app.id) : [...p,app.id]
    }
    function items() {
        const rows=[]
        for (const id of pinned) {
            const app=shelf.lookup(id)
            if (app && !app.noDisplay) rows.push({app,id:app.id,handles:[]})
            else if (id==="thunar") rows.push({app:null,id,handles:[]})
        }
        for (const w of windows) {
            const match=entry(w)
            const id=match?.id || (w.appId || "").replace(/^org\.tensakios\./,"tensaki-")
            let row=id ? rows.find(r=>r.id===id) : null
            if (!row) {row={app:match,id,handles:[]};rows.push(row)}
            row.handles.push(w)
        }
        return rows
    }
    readonly property var dockRows: items()
    function focus(w) {
        if(!w) return
        if(w.minimized)w.minimized=false
        w.activate()
    }
    function invoke(row) {
        menu=false
        if (!row.handles.length) {
            if (row.id.toLowerCase()==="thunar") Quickshell.execDetached(["thunar"])
            else shelf.lookup(row.id)?.execute()
            return
        }
        const pos=row.handles.indexOf(ToplevelManager.activeToplevel)
        focus(row.handles[(pos+1)%row.handles.length])
    }
    function context(row) {
        menuEntry=row.app
        selected=row.handles.find(w=>w.activated) || row.handles[0] || null
        menu=true;held=true;hide.restart()
    }
    function toggle() {
        menu=false
        if (!SessionManager.locked) open=!open
    }
    Connections {
        target: SessionManager
        function onLockedChanged() {if(SessionManager.locked){shelf.open=false;shelf.menu=false}}
    }
    IpcHandler {
        target:"tensaki"
        function toggle(): void {shelf.toggle()}
        function windows(): void {
            const w=ToplevelManager.activeToplevel
            if(w) shelf.context({app:shelf.entry(w),handles:[w]})
        }
    }
    Timer {
        id:hide
        interval:650
        running:true
        onTriggered:if(!hover.hovered){shelf.held=false;shelf.menu=false}
    }
    component Action: Button {
        id:key
        property bool chosen:false
        hoverEnabled:true
        implicitHeight:38
        leftPadding:14;rightPadding:14
        contentItem:Text {
            text:key.text;color:key.chosen||key.hovered||key.activeFocus?shelf.selectionInk:shelf.ink
            horizontalAlignment:Text.AlignHCenter;verticalAlignment:Text.AlignVCenter
            font.family:"Rubik";font.pixelSize:14;font.weight:Font.Medium
        }
        background:Rectangle {
            color:key.chosen||key.hovered||key.activeFocus?shelf.accent:"transparent"
            radius:height/2
            Behavior on color {ColorAnimation{duration:shelf.speed}}
        }
    }
    // One small, non-focusable surface follows the active window. No compositor plugin.
    PanelWindow {
        id: controls
        readonly property var client: Hypr.activeToplevel
        readonly property var target: client?.wayland ?? null
        readonly property var frame: client?.lastIpcObject ?? null
        screen: Quickshell.screens.find(s => s.name===client?.monitor?.name) ?? null
        visible: !!screen && !SessionManager.locked && !shelf.open && !shelf.menu &&
                 !!target && target.activated && !target.fullscreen && !target.minimized &&
                 !!frame?.at && frame.mapped && !frame.hidden && !target.appId?.startsWith("org.tensakios.")
        color: "transparent"
        implicitWidth: 89
        implicitHeight: 30
        anchors { left: true; top: true }
        margins.left: Math.round(Math.max(2,Math.min((screen?.width ?? 1280)-93,
                                           (frame?.at?.[0] ?? 0) - (screen?.x ?? 0) + 8)))
        margins.top: Math.round(Math.max(2,(frame?.at?.[1] ?? 0) - (screen?.y ?? 0) - 32))
        WlrLayershell.namespace: "tensakios-window-controls"
        WlrLayershell.layer: WlrLayer.Top
        WlrLayershell.exclusionMode: ExclusionMode.Ignore
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
        Rectangle {
            anchors.fill: parent
            color: shelf.surface
            radius: 15
            WindowControls {
                anchors.centerIn: parent
                handle: controls.target
                speed: shelf.speed
                ru: shelf.ru
            }
        }
    }
    PanelWindow {
        id:dock
        color:"transparent"
        visible:!shelf.open && !SessionManager.locked
        anchors.bottom:true
        WlrLayershell.namespace:"tensakios-shelf"
        WlrLayershell.layer:WlrLayer.Top
        WlrLayershell.exclusionMode:ExclusionMode.Ignore
        readonly property bool showing: shelf.held || hover.hovered || !shelf.overlap || shelf.menu
        implicitWidth:Math.min(shelf.screenWidth-32,Math.max(shelf.menu?490:0,28+shelf.unit*(1+shelf.dockRows.length)))
        implicitHeight:showing ? shelf.unit+31+(shelf.menu?54:0) : 4
        HoverHandler {
            id:hover
            onHoveredChanged:{if(hovered){hide.stop();shelf.held=true}else hide.restart()}
        }
        Rectangle {
            id:line
            anchors.horizontalCenter:parent.horizontalCenter;anchors.bottom:parent.bottom
            height:3;width:Math.min(64,parent.width)
            radius:2;color:shelf.palette.m3outline;opacity:dock.showing?0:0.55
        }
        Rectangle {
            anchors.bottom:parent.bottom;anchors.horizontalCenter:parent.horizontalCenter
            anchors.bottomMargin:dock.showing ? 9 : -height
            width:Math.min(parent.width,28+shelf.unit*(1+shelf.dockRows.length))
            height:shelf.unit+14;radius:height*.42;color:shelf.surface
            border.width:1;border.color:shelf.palette.m3outlineVariant
            Behavior on anchors.bottomMargin {NumberAnimation{duration:shelf.speed;easing.type:Easing.OutCubic}}
            RowLayout {
                anchors.fill:parent;anchors.margins:8;spacing:0
                ToolButton {
                    id:launch
                    Layout.preferredWidth:shelf.unit;Layout.preferredHeight:shelf.unit
                    Accessible.name:shelf.tr2("Пуск","Start");ToolTip.text:Accessible.name;ToolTip.visible:hovered
                    onClicked:Quickshell.execDetached(["tensaki-start"])
                    TapHandler { acceptedButtons:Qt.RightButton; onTapped:shelf.toggle() }
                    background:Canvas {
                        property real phase:launch.hovered?2:1
                        Behavior on phase{NumberAnimation{duration:shelf.speed}}
                        onPhaseChanged:requestPaint()
                        onPaint:{const c=getContext("2d");Morph.paint(c,width,height,phase)}
                    }
                    contentItem:Item {
                        Image {
                            anchors.centerIn:parent
                            width:Math.round(shelf.unit*0.55)
                            height:width
                            fillMode:Image.PreserveAspectFit
                            source:"file:///usr/share/tensakios/symbol-black-128.png"
                            smooth:true
                            mipmap:true
                        }
                    }
                }
                ListView {
                    id:dockList
                    orientation:ListView.Horizontal
                    Layout.fillWidth:true;Layout.fillHeight:true;clip:true
                    model:shelf.dockRows
                    delegate:Item {
                        id:cell
                        required property var modelData
                        width:shelf.unit;height:dockList.height
                        readonly property bool active:modelData.handles.some(w=>w && w.activated)
                        Rectangle {
                            anchors.centerIn:parent;width:parent.width-3;height:parent.height-2;radius:16
                            color:shelf.accent;opacity:mouse.containsMouse?1:0
                            Behavior on opacity {NumberAnimation{duration:shelf.speed}}
                        }
                        AppIcon {
                            anchors.centerIn:parent;anchors.verticalCenterOffset:mouse.containsMouse?-4:-2
                            size:Math.round(shelf.unit*.68);app:cell.modelData.app
                            desktopId:cell.modelData.id || ""
                            backing:mouse.containsMouse?shelf.accent:shelf.surface
                            scale:mouse.containsMouse?1.1:1
                            Behavior on scale{NumberAnimation{duration:shelf.speed;easing.type:Easing.OutCubic}}
                        }
                        Rectangle {
                            visible:cell.modelData.handles.length>0
                            anchors.horizontalCenter:parent.horizontalCenter;anchors.bottom:parent.bottom
                            width:cell.active?14:5;height:4;radius:2;color:shelf.ink
                            Behavior on width{NumberAnimation{duration:shelf.speed}}
                        }
                        MouseArea {
                            id:mouse;anchors.fill:parent;hoverEnabled:true
                            acceptedButtons:Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
                            ToolTip.visible:containsMouse&&!shelf.menu;ToolTip.delay:350
                            ToolTip.text:cell.modelData.app?.name || cell.modelData.handles[0]?.title || ""
                            onClicked:e=>{
                                if(e.button===Qt.RightButton)shelf.context(cell.modelData)
                                else if(e.button===Qt.MiddleButton && cell.modelData.app)cell.modelData.app.execute()
                                else shelf.invoke(cell.modelData)
                            }
                        }
                    }
                }
            }
        }
        Rectangle {
            visible:shelf.menu
            anchors.top:parent.top;anchors.horizontalCenter:parent.horizontalCenter
            width:controls.implicitWidth+14;height:48;radius:23;color:shelf.surface
            RowLayout {
                id:controls;anchors.centerIn:parent;spacing:1
                Action {
                    visible:!!shelf.menuEntry
                    text:shelf.pinnedId(shelf.menuEntry?.id)?shelf.tr2("Открепить","Unpin"):shelf.tr2("Закрепить","Pin")
                    onClicked:{shelf.pin(shelf.menuEntry);shelf.menu=false}
                }
                Action {
                    text:"−";visible:!!shelf.selected
                    Accessible.name:shelf.tr2("Свернуть","Minimize")
                    ToolTip.visible:hovered;ToolTip.text:Accessible.name
                    onClicked:{shelf.selected.minimized=true;shelf.menu=false}
                }
                Action {
                    text:shelf.selected?.maximized?"❐":"□";visible:!!shelf.selected
                    Accessible.name:shelf.tr2("Развернуть или восстановить","Maximize or restore")
                    ToolTip.visible:hovered;ToolTip.text:Accessible.name
                    onClicked:{shelf.selected.maximized=!shelf.selected.maximized;shelf.menu=false}
                }
                Action {
                    text:"×";visible:!!shelf.selected
                    Accessible.name:shelf.tr2("Закрыть окно","Close window")
                    ToolTip.visible:hovered;ToolTip.text:Accessible.name
                    onClicked:{shelf.selected.close();shelf.menu=false}
                }
            }
        }
    }
    LazyLoader {
        active:shelf.open
        PanelWindow {
            id:pad
            color:"transparent"
            screen:dock.screen
            WlrLayershell.namespace:"tensakios-launchpad"
            WlrLayershell.keyboardFocus:WlrKeyboardFocus.Exclusive
            WlrLayershell.exclusionMode:ExclusionMode.Ignore
            WlrLayershell.layer:WlrLayer.Overlay
            anchors.top:true;anchors.left:true;anchors.bottom:true;anchors.right:true
            readonly property var sections:["","Network","Office","Graphics","AudioVideo","Game","Development","Settings","System","Utility"]
            property int category:0
            readonly property var apps:DesktopEntries.applications.values.filter(app=>{
                if(!app || app.noDisplay || !app.name)return false
                if(category!==0&&!app.categories.includes(sections[category]))return false
                return [app.name,app.genericName,app.id,...app.keywords].join(" ").toLocaleLowerCase().includes(search.text.trim().toLocaleLowerCase())
            }).sort((a,b)=>a.name.localeCompare(b.name))
            onAppsChanged:grid.currentIndex=apps.length?0:-1
            function go(i) {
                const a=apps[i]
                if(!a)return
                shelf.open=false
                a.execute()
            }
            function select(i) {
                grid.currentIndex=Math.max(0,Math.min(apps.length-1,i))
                grid.positionViewAtIndex(grid.currentIndex,GridView.Contain)
            }
            Shortcut {sequence:"Escape";onActivated:shelf.open=false}
            Rectangle {
                anchors.fill:parent;color:Qt.rgba(0,0,0,.52)
                TapHandler {onTapped:shelf.open=false}
            }
            Rectangle {
                id:card
                anchors.centerIn:parent
                width:Math.min(1050,parent.width-44);height:Math.min(790,parent.height-48)
                color:shelf.palette.m3surface;radius:36
                transformOrigin:Item.Bottom
                NumberAnimation on scale {from:.82;to:1;duration:shelf.speed;easing.type:Easing.OutCubic}
                NumberAnimation on opacity {from:0;to:1;duration:shelf.speed}
                ColumnLayout {
                    anchors.fill:parent;anchors.margins:25;spacing:12
                    RowLayout {
                        Layout.fillWidth:true
                        Text {text:"Launchpad";color:shelf.ink;font.family:"Rubik";font.pixelSize:30;font.weight:Font.DemiBold}
                        TextField {
                            id:search;Layout.fillWidth:true;Layout.preferredHeight:46
                            placeholderText:shelf.tr2("Найти приложение","Search applications")
                            color:shelf.ink;placeholderTextColor:shelf.palette.m3onSurfaceVariant
                            background:Rectangle{color:shelf.surface;radius:23}
                            leftPadding:18;selectByMouse:true;focus:true
                            onAccepted:pad.go(grid.currentIndex)
                            Keys.onDownPressed:pad.select(grid.currentIndex+grid.columns)
                            Keys.onUpPressed:pad.select(grid.currentIndex-grid.columns)
                            Keys.onRightPressed:e=>{if(cursorPosition===length)pad.select(grid.currentIndex+1);else e.accepted=false}
                            Keys.onLeftPressed:e=>{if(!text.length)pad.select(grid.currentIndex-1);else e.accepted=false}
                            Keys.onTabPressed:e=>{pad.category=(pad.category+1)%pad.sections.length;e.accepted=true}
                        }
                        Action {text:"×";Accessible.name:shelf.tr2("Закрыть","Close");onClicked:shelf.open=false}
                    }
                    Flow {
                        Layout.fillWidth:true;spacing:4
                        Repeater {
                            model:shelf.ru?["Все","Интернет","Офис","Графика","Медиа","Игры","Разработка","Настройки","Система","Утилиты"]:["All","Internet","Office","Graphics","Media","Games","Development","Settings","System","Tools"]
                            Action {
                                required property int index
                                required property string modelData
                                text:modelData;chosen:index===pad.category
                                onClicked:{pad.category=index;search.forceActiveFocus()}
                            }
                        }
                    }
                    GridView {
                        id:grid;Layout.fillWidth:true;Layout.fillHeight:true;clip:true
                        readonly property int columns:Math.max(2,Math.floor(width/134))
                        cellWidth:width/columns;cellHeight:124
                        model:pad.apps;boundsBehavior:Flickable.StopAtBounds
                        ScrollBar.vertical:ScrollBar{}
                        Text {anchors.centerIn:parent;visible:!grid.count;text:shelf.tr2("Ничего не найдено","No matches");color:shelf.ink}
                        delegate:Item {
                            id:tile
                            required property int index
                            required property var modelData
                            width:grid.cellWidth;height:grid.cellHeight
                            Rectangle {
                                anchors.fill:parent;anchors.margins:4;radius:23
                                color:tile.GridView.isCurrentItem?shelf.accent:aim.containsMouse?shelf.surface:"transparent"
                                Behavior on color{ColorAnimation{duration:shelf.speed}}
                            }
                            Column {
                                anchors.centerIn:parent;spacing:8
                                AppIcon {
                                    anchors.horizontalCenter:parent.horizontalCenter
                                    size:54;app:tile.modelData
                                    backing:tile.GridView.isCurrentItem?shelf.accent:aim.containsMouse?shelf.surface:shelf.palette.m3surface
                                }
                                Text {
                                    width:tile.width-16;maximumLineCount:2;wrapMode:Text.Wrap;elide:Text.ElideRight
                                    text:tile.modelData.name;textFormat:Text.PlainText;font.family:"Rubik";font.pixelSize:14
                                    horizontalAlignment:Text.AlignHCenter;color:tile.GridView.isCurrentItem?shelf.selectionInk:shelf.ink
                                }
                            }
                            MouseArea {
                                id:aim;anchors.fill:parent;hoverEnabled:true;acceptedButtons:Qt.LeftButton|Qt.RightButton
                                onClicked:e=>{if(e.button===Qt.RightButton)shelf.pin(tile.modelData);else pad.go(tile.index)}
                            }
                            Action {
                                visible:aim.containsMouse||hovered||shelf.pinnedId(tile.modelData.id)
                                anchors.right:parent.right;anchors.top:parent.top;anchors.margins:6
                                implicitWidth:32;implicitHeight:32;leftPadding:0;rightPadding:0
                                text:shelf.pinnedId(tile.modelData.id)?"●":"+"
                                Accessible.name:shelf.tr2("Закрепить или открепить","Pin or unpin")
                                onClicked:{shelf.pin(tile.modelData);search.forceActiveFocus()}
                            }
                        }
                    }
                }
            }
        }
    }
}
