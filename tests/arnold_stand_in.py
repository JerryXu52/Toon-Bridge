"""A tiny Maya plug-in with node types named like Arnold's lights, so their conversion can be tested
on a computer without Arnold (tests/limits_smoke.py). Never loaded by Toon Bridge itself."""
import maya.OpenMaya as om
import maya.OpenMayaMPx as mpx


def _make(attrs):
    class Node(mpx.MPxLocatorNode):
        @staticmethod
        def create():
            return mpx.asMPxPtr(Node())

        @staticmethod
        def init():
            num = om.MFnNumericAttribute()
            for name, value in attrs.items():
                if name == "color":
                    a = num.createColor(name, name)
                    num.setDefault(1.0, 1.0, 1.0)
                elif isinstance(value, bool):
                    a = num.create(name, name, om.MFnNumericData.kBoolean, value)
                else:
                    a = num.create(name, name, om.MFnNumericData.kFloat, value)
                Node.addAttribute(a)
    return Node


AREA = _make({"intensity": 1.0, "exposure": 0.0, "color": 1, "normalize": True, "aiCastShadows": True})
DOME = _make({"intensity": 1.0, "exposure": 0.0, "color": 1})


def initializePlugin(obj):
    p = mpx.MFnPlugin(obj, "Toon Bridge tests", "1.0")
    p.registerNode("aiAreaLight", om.MTypeId(0x0007F101), AREA.create, AREA.init, mpx.MPxNode.kLocatorNode)
    p.registerNode("aiSkyDomeLight", om.MTypeId(0x0007F102), DOME.create, DOME.init, mpx.MPxNode.kLocatorNode)


def uninitializePlugin(obj):
    p = mpx.MFnPlugin(obj)
    p.deregisterNode(om.MTypeId(0x0007F101))
    p.deregisterNode(om.MTypeId(0x0007F102))
