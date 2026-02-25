"""BlenderAgent Addon — TCP socket server that runs inside Blender.

This addon creates a TCP server in Blender's main thread (via timer),
allowing external processes (the MCP server) to send commands and
receive results including scene info, code execution, and screenshots.

Install: Edit > Preferences > Add-ons > Install... > select this file
Enable: Check the box next to "Interface: BlenderAgent MCP"
"""

bl_info = {
    "name": "BlenderAgent MCP",
    "author": "BlenderAgent Team",
    "version": (0, 1, 0),
    "blender": (3, 6, 0),
    "location": "View3D > Sidebar > BlenderAgent",
    "description": "TCP server for AI-powered 3D modeling via Model Context Protocol",
    "category": "Interface",
}

import bpy

from .addon import (
    BLENDERAGENT_OT_start_server,
    BLENDERAGENT_OT_stop_server,
    BLENDERAGENT_PT_panel,
    BlenderAgentProperties,
)


def register():
    bpy.utils.register_class(BlenderAgentProperties)
    bpy.utils.register_class(BLENDERAGENT_OT_start_server)
    bpy.utils.register_class(BLENDERAGENT_OT_stop_server)
    bpy.utils.register_class(BLENDERAGENT_PT_panel)
    bpy.types.Scene.blenderagent = bpy.props.PointerProperty(type=BlenderAgentProperties)


def unregister():
    del bpy.types.Scene.blenderagent
    bpy.utils.unregister_class(BLENDERAGENT_PT_panel)
    bpy.utils.unregister_class(BLENDERAGENT_OT_stop_server)
    bpy.utils.unregister_class(BLENDERAGENT_OT_start_server)
    bpy.utils.unregister_class(BlenderAgentProperties)


if __name__ == "__main__":
    register()
