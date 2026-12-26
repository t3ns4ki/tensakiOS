import QtQuick
Rectangle {
    color: "#000000"
    function onActivate() {}
    function onLeave() {}
    Image { anchors.centerIn:parent; width:parent.width*0.48; fillMode:Image.PreserveAspectFit; source:"logo.png" }
}
