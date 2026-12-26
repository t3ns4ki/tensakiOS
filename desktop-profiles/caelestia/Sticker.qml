pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import Quickshell
import Quickshell.Io
import Caelestia.Services

Item {
    id: tile
    required property string slotName
    readonly property string base: (Quickshell.env("XDG_CONFIG_HOME") || Quickshell.env("HOME")+"/.config")+"/tensakios/"+slotName
    property bool present: false
    FileView {
        path:tile.base+".json"
        printErrors:false
        watchChanges:true
        onFileChanged: reload()
        onLoaded: {
            tile.present=false
            try { tile.present=!!JSON.parse(text()).revision } catch(e) {}
        }
    }
    Loader {
        anchors.fill:parent
        active:tile.visible && tile.present
        sourceComponent:AnimatedImage {
            cache:false
            asynchronous:true
            playing:visible
            source:"file://"+tile.base+".image"
            fillMode:Image.PreserveAspectFit
            onStatusChanged:if (status===Image.Error) tile.present=false
        }
    }
    Button {
        anchors.centerIn:parent
        width:tile.present ? tile.width : Math.max(1,Math.min(62,tile.width,tile.height))
        height:tile.present ? tile.height : width
        Accessible.name:tile.present ? "Change sticker" : "Add sticker"
        onClicked:Quickshell.execDetached(["/usr/bin/tensaki-sticker",tile.slotName])
        background:Rectangle {
            radius:width*0.38
            color:Colours.palette.m3primaryContainer
            visible:!tile.present
        }
        contentItem:Text {
            text:tile.present ? "" : "+"
            color:Colours.palette.m3onPrimaryContainer
            font.pixelSize:Math.max(1,Math.round(parent.height*.62))
            horizontalAlignment:Text.AlignHCenter
            verticalAlignment:Text.AlignVCenter
        }
    }
}
