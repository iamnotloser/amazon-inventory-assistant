from datetime import date, timedelta
from math import ceil

WEIGHTS = (0.4, 0.3, 0.2, 0.1)

def forecast(item, params, today=None):
    today = today or date.today()
    sales = item.get('sales', {})
    periods = (3, 7, 14, 30)
    warnings = []
    if any(sales.get(str(p)) is None or sales[str(p)] < 0 for p in periods):
        return {'status': '数据待确认', 'warnings': ['缺少有效的 3、7、14、30 天销量，无法计算建议。'], 'sku': item['sku'], 'site': item['site']}
    daily = sum(sales[str(p)] / p * w for p, w in zip(periods, WEIGHTS))
    if daily <= 0:
        return {'status': '数据待确认', 'warnings': ['平均日销量为零，无法计算可售天数及建议。'], 'sku': item['sku'], 'site': item['site']}
    available = item['available']
    local = item.get('local', 0)
    box = item.get('box_size')
    if not box or box <= 0:
        warnings.append('缺少有效装箱数，无法生成整箱建议。')
    lead_ship = params['transport'] + params['receiving']
    lead_purchase = params['purchase'] + lead_ship
    horizon = max(params['horizon'], lead_purchase + params['target_days'], lead_ship + params['target_days'])
    # Only confirmed shipments with a valid available date count; planned shipments are shown but excluded.
    arrivals = {}
    counted, excluded = [], []
    for shipment in item.get('shipments', []):
        try:
            arrival = date.fromisoformat(shipment.get('available_date') or '')
        except ValueError:
            arrival = None
        if shipment.get('status') == 'confirmed' and arrival and arrival >= today and shipment.get('quantity', 0) > 0:
            day = (arrival - today).days
            arrivals[day] = arrivals.get(day, 0) + shipment['quantity']
            counted.append(shipment)
        else:
            excluded.append(shipment)
    if excluded:
        warnings.append('未确认、到货日期缺失或已过期的计划未计入，请核实。')
    balance = float(available)
    points, first_shortage, safety_breach = [], None, None
    # Arrivals happen at the start of the day, before that day's demand.
    for day in range(horizon + 1):
        balance += arrivals.get(day, 0)
        if day > 0:
            balance -= daily
        if balance < 0 and first_shortage is None:
            first_shortage = day
        if balance < daily * params['safety'] and safety_breach is None:
            safety_breach = day
        points.append({'date': (today + timedelta(days=day)).isoformat(), 'day': day, 'balance': round(balance, 2), 'arrival': arrivals.get(day, 0)})
    # Provisional planning policy: protect demand until arrival + target coverage, plus safety days.
    # Expected stock position includes only confirmed arrivals by target date.
    def required(lead):
        target = lead + params['target_days']
        arrivals_by = sum(q for d, q in arrivals.items() if d <= target)
        return max(0, ceil(daily * (target + params['safety']) - available - arrivals_by))
    ship_raw = min(local, required(lead_ship))
    ship = min(local // box * box, ceil(ship_raw / box) * box) if box else None
    # Local stock is allocated first; confirmed inbound is already reflected in required().
    purchase_raw = max(0, required(lead_purchase) - local)
    purchase = ceil(purchase_raw / box) * box if box else None
    # The deadline is the first projected safety-stock breach minus transport and receiving.
    # A past deadline indicates that normal shipping can no longer guarantee the buffer.
    ship_deadline = (today + timedelta(days=safety_breach - lead_ship)) if ship and safety_breach is not None else None
    ship_timing = ('待确认' if ship is None else '暂无发货建议' if ship == 0 else
                   '规划期内未发现安全库存缺口' if ship_deadline is None else
                   '已超过建议发货日期' if ship_deadline < today else
                   '建议今天发货' if ship_deadline == today else '建议最迟发货')
    if ship is not None and ship_raw > ship:
        warnings.append('本地仓整箱数量不足，发货建议已受本地库存限制。')
    urgent = first_shortage is not None and first_shortage <= lead_ship
    status = '需立即关注' if urgent else ('需要备货' if (ship or 0) > 0 or (purchase or 0) > 0 else '暂不需要备货')
    if not box:
        status = '数据待确认'
    return {'sku': item['sku'], 'site': item['site'], 'status': status, 'daily': round(daily, 2),
      'coverage': round(available / daily, 1), 'shortage_date': (today + timedelta(days=first_shortage)).isoformat() if first_shortage is not None else None,
      'ship_qty': ship, 'purchase_qty': purchase, 'ship_raw': ship_raw, 'purchase_raw': purchase_raw,
      'ship_deadline': ship_deadline.isoformat() if ship_deadline else None, 'ship_timing': ship_timing,
      'safety_breach_date': (today + timedelta(days=safety_breach)).isoformat() if safety_breach is not None else None,
      'ship_lead': lead_ship, 'purchase_lead': lead_purchase, 'safety': params['safety'], 'target_days': params['target_days'],
      'counted_shipments': counted, 'excluded_shipments': excluded, 'warnings': warnings, 'timeline': points}
