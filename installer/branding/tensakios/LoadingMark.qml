// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import "Loading.js" as Loading

Canvas {
    id: mark
    property bool running: false
    property bool reducedMotion: false
    property string rest: "Cookie9Sided"
    property real positionMs: 0
    property real activity: 0
    property color ink: "#eeeeee"
    implicitWidth: 48
    implicitHeight: 48
    onRestChanged: requestPaint()
    onVisibleChanged: if (visible) requestPaint()
    onReducedMotionChanged: {
        if (reducedMotion) { positionMs=0; activity=0 }
        requestPaint()
    }
    FrameAnimation {
        running: mark.visible && !mark.reducedMotion && (mark.running || mark.activity>0)
        property real pending: 0
        onTriggered: {
            pending+=frameTime*1000
            if (pending<15) return
            const dt=Math.min(pending,65)
            pending=0
            mark.activity=Math.max(0,Math.min(1,mark.activity+(mark.running?1:-1)*dt/260))
            mark.positionMs=(mark.positionMs+dt*(mark.running?1:Loading.ease(mark.activity)))%Loading.duration()
            mark.requestPaint()
        }
    }
    onPaint:Loading.trace(getContext("2d"),width,height,positionMs,rest,Loading.ease(activity),ink.toString())
}
