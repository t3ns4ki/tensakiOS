import QtQuick
import QtTest
import "../../desktop-profiles/caelestia" as Shelf

TestCase {
    name: "WindowControls"
    when: windowShown
    width: 130
    height: 48
    visible: true
    QtObject {
        id: target
        property bool minimized: false
        property bool maximized: false
        property bool closed: false
        function close() {closed = true}
    }
    Shelf.WindowControls {
        id: bar
        handle: target
        ru: true
        speed: 0
    }
    function test_controls() {
        const row = bar.children
        mouseClick(row[1])
        compare(target.minimized, true)
        mouseClick(row[2])
        compare(target.maximized, true)
        mouseClick(row[2])
        compare(target.maximized, false)
        mouseClick(row[0])
        compare(target.closed, true)
    }
}
