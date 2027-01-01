import QtQuick
import RinUI as Rin

Rectangle {
    id: root

    property string iconName: ""
    property string glyph: ""
    property int iconSize: 13
    property bool active: true
    property var colors
    signal clicked()

    width: 22
    height: 22
    radius: 6
    color: (mouse.containsMouse && active)
        ? (colors ? colors.accentSoft : "#1A2563EB")
        : "transparent"
    opacity: active ? 1.0 : 0.32
    scale: (mouse.pressed && active) ? 0.92 : 1.0

    Behavior on color { ColorAnimation { duration: 120 } }
    Behavior on scale { NumberAnimation { duration: 90; easing.type: Easing.OutCubic } }

    Rin.IconWidget {
        visible: root.iconName !== ""
        anchors.centerIn: parent
        icon: root.iconName
        size: root.iconSize
        color: (mouse.containsMouse && root.active)
            ? (root.colors ? root.colors.accent : "#2563EB")
            : (root.colors ? root.colors.inkMuted : "#475569")
    }

    Text {
        visible: root.iconName === "" && root.glyph !== ""
        anchors.centerIn: parent
        text: root.glyph
        color: (mouse.containsMouse && root.active)
            ? (root.colors ? root.colors.accent : "#2563EB")
            : (root.colors ? root.colors.inkMuted : "#475569")
        font.family: ctrl.effectiveAppFont
        font.pixelSize: 12
        font.weight: Font.DemiBold

        Behavior on color { ColorAnimation { duration: 120 } }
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
