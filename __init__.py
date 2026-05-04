def classFactory(iface):
    from .plugin_ui import GeoStreamPlugin
    return GeoStreamPlugin(iface)