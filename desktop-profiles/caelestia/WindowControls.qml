// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Controls

Row {
    id: controls
    required property var handle
    required property bool ru
    property int speed: 120
    spacing: 1
    HoverHandler { id: group }
    Repeater {
        model: 3
        ToolButton {
            id: action
            required property int index
            width: 25
            height: 28
            enabled: !!controls.handle
            readonly property bool restore: controls.handle?.maximized ?? false
            Accessible.name: (controls.ru
                ? ["Закрыть окно", "Свернуть", restore ? "Восстановить" : "Развернуть"]
                : ["Close window", "Minimize", restore ? "Restore" : "Maximize"])[index]
            ToolTip.text: Accessible.name
            ToolTip.visible: hovered
            ToolTip.delay: 500
            background: Rectangle {
                anchors.centerIn: parent
                implicitWidth: 16
                implicitHeight: 16
                width: 16
                height: width
                radius: width/2
                color: ["#ff655c","#ffbf44","#42cb6e"][action.index]
                border.color: action.visualFocus ? "#ffffff" : "#30121620"
                border.width: action.visualFocus ? 2 : 1
                scale: action.down ? 0.83 : action.hovered ? 1.13 : 1
                Behavior on scale { NumberAnimation { duration: controls.speed; easing.type: Easing.OutBack } }
            }
            contentItem: Text {
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
                text: ["×", "−", action.restore ? "↙" : "↗"][action.index]
                font.pixelSize: 13
                font.bold: true
                color: "#202028"
                opacity: group.hovered || action.visualFocus ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: controls.speed } }
            }
            onClicked: {
                const target = controls.handle
                if (!target) return
                if (index === 0) target.close()
                else if (index === 1) target.minimized = true
                else target.maximized = !target.maximized
            }
        }
    }
}
