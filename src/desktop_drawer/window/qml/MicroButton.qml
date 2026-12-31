import QtQuick

Rectangle {
    id: root

    property string glyph: ""
    property bool active: true
    property var colors
    signal clicked()

    width: 20
    height: 20
    radius: 5
    color: mouse.containsMouse && active ? (colors ? colors.accentSoft : "transparent") : "transparent"
    opacity: active ? 1.0 : 0.35

    Text {
        anchors.centerIn: parent
        text: root.glyph
        color: root.colors ? root.colors.inkMuted : "#64748B"
        font.pixelSize: 13
        font.weight: Font.DemiBold
    }

    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        enabled: root.active
        cursorShape: Qt.PointingHandCursor
        onClicked: root.clicked()
    }
}
