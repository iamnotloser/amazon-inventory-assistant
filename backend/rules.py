"""Resolve each planning parameter independently with an explicit source."""

def resolve_params(defaults, rules, item):
    resolved = dict(defaults)
    sources = {key: '全局默认' for key in defaults}
    for kind, identifier, label in (
        ('sites', item['site'], '站点'),
        ('skus', item['sku'], 'SKU'),
    ):
        for key, value in rules.get(kind, {}).get(identifier, {}).items():
            if key in resolved and value is not None:
                resolved[key] = value
                sources[key] = f'{label}：{identifier}'
    for key, value in rules.get('site_skus', {}).get(item['site'], {}).get(item['sku'], {}).items():
        if key in resolved and value is not None:
            resolved[key] = value
            sources[key] = f"站点 + SKU：{item['site']} / {item['sku']}"
    return resolved, sources
