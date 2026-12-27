from datetime import date, timedelta

DEFAULTS = {'purchase':25, 'transport':40, 'receiving':7, 'safety':7, 'target_days':30, 'horizon':120}

def with_mock_logistics(item):
    """Supply illustrative logistics for built-in demo shipments without changing stored data."""
    if not item.get('sku','').startswith('DEMO-') or not item.get('shop','').startswith('模拟店铺'):
        return item
    routes = [('海运',45),('铁运',30),('空运',12)] if item.get('site') != '英国' else [('海运',55),('卡航',25),('空运',10)]
    shipments=[]
    for index, shipment in enumerate(item.get('shipments',[])):
        # Existing logistics fields, even partial ones, are authoritative.
        if any(k in shipment for k in ('ship_date','arrival_date','shipping_method','transit_days')):
            shipments.append(shipment); continue
        try:
            available=date.fromisoformat(shipment.get('available_date') or '')
        except (TypeError, ValueError):
            shipments.append(shipment); continue
        method, duration=routes[(sum(map(ord,item['sku']))+index) % len(routes)]
        arrival=available-timedelta(days=7)
        shipments.append({**shipment,'ship_date':(arrival-timedelta(days=duration)).isoformat(),
                          'arrival_date':arrival.isoformat(),'shipping_method':method,
                          'transit_days':duration,'logistics_source':'mock'})
    return {**item,'shipments':shipments}

def extra_seed():
    """Synthetic products inspired by kitchen storage categories, never source inventory."""
    today = date.today()
    def item(code, name, site, available, local, daily, days, quantity, status='confirmed', shop='模拟店铺 B'):
        shipment = [] if days is None else [{'available_date':(today + timedelta(days=days)).isoformat(),'quantity':quantity,'status':status}]
        return {'sku':code,'name':name,'site':site,'shop':shop,'asin':'模拟商品',
                'available':available,'local':local,'sales':{str(n):daily*n for n in (3,7,14,30)},'box_size':24,'shipments':shipment}
    return [
        item('DEMO-201','带刷架水槽收纳架 · 黑色','美国',88,240,5,28,144),
        item('DEMO-202','加大水槽收纳架 · 白色','美国',260,144,4,42,120),
        item('DEMO-203','带挂钩厨房收纳架 · 银色','加拿大',112,96,3,34,96),
        item('DEMO-204','海绵沥水架 · 黑色','加拿大',54,120,2,30,72,'planned'),
        item('DEMO-205','加大水槽收纳架 · 白色','英国',190,168,3,38,120),
        item('DEMO-206','水槽边置物架 · 黑色','德国',75,120,2,36,96),
        item('DEMO-207','厨房海绵收纳架 · 白色','英国',240,72,2,None,0),
        item('DEMO-208','带挂钩水槽收纳架 · 黑色','德国',44,96,3,25,120),
        item('DEMO-301','台面水槽收纳架 · 白色','美国',105,120,3,32,96,shop='模拟店铺 C'),
        item('DEMO-302','厨房抹布沥水架 · 银色','加拿大',180,96,2,40,72,shop='模拟店铺 C'),
        item('DEMO-303','水槽刷具置物架 · 黑色','英国',45,144,3,27,120,shop='模拟店铺 C'),
        item('DEMO-304','厨房海绵整理架 · 白色','德国',120,48,2,None,0,shop='模拟店铺 C'),
        item('DEMO-401','伸缩水槽收纳架 · 银色','美国',310,240,6,35,192,shop='模拟店铺 D'),
        item('DEMO-402','双层水槽置物架 · 黑色','加拿大',72,144,3,30,96,shop='模拟店铺 D'),
        item('DEMO-403','厨房沥水收纳架 · 白色','英国',162,120,2,48,96,shop='模拟店铺 D'),
        item('DEMO-404','厨房水槽整理架 · 银色','德国',58,96,2,33,72,shop='模拟店铺 D'),
        item('DEMO-501','厨房水槽置物篮 · 黑色','美国',66,192,4,26,144,shop='模拟店铺 E'),
        item('DEMO-502','加大海绵收纳架 · 白色','加拿大',210,96,2,38,96,shop='模拟店铺 E'),
        item('DEMO-503','带刷架厨房收纳架 · 银色','英国',94,120,3,32,96,shop='模拟店铺 E'),
        item('DEMO-504','水槽边沥水篮 · 白色','德国',145,72,2,40,72,shop='模拟店铺 E'),
    ]

def seed():
    today = date.today()
    def delivery(day, qty, status='confirmed'):
        return {'available_date': (today + timedelta(days=day)).isoformat(), 'quantity':qty, 'status':status}
    def sku(code, name, site, available, local, sales, box, shipments):
        return {'sku':code, 'name':name, 'site':site, 'shop':'模拟店铺', 'asin':'模拟商品', 'available':available, 'local':local, 'sales':sales, 'box_size':box, 'shipments':shipments}
    return [
        sku('DEMO-101','厨房收纳架','美国',300,480,{'3':30,'7':70,'14':140,'30':300},24,[delivery(35,240),delivery(80,240)]),
        sku('DEMO-102','硅胶收纳盒','美国',60,120,{'3':18,'7':42,'14':84,'30':180},24,[delivery(30,120)]),
        sku('DEMO-103','浴室置物架','英国',1200,0,{'3':9,'7':21,'14':42,'30':90},12,[]),
        sku('DEMO-101','厨房收纳架','加拿大',220,96,{'3':6,'7':14,'14':28,'30':60},24,[delivery(50,96,'planned')]),
        sku('DEMO-104','水槽整理架','德国',120,60,{'3':9,'7':21,'14':42,'30':None},12,[]),
    ] + extra_seed()

def add_missing_examples(record):
    """Add only new demo entries; never replace existing rows or assignments."""
    rows = record.get('items', [])
    keys = {(row['shop'], row['site'], row['sku']) for row in rows}
    additions = [row for row in extra_seed() if (row['shop'], row['site'], row['sku']) not in keys]
    return {**record, 'items': [*rows, *additions]}, len(additions)
