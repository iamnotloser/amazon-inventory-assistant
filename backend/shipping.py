from datetime import date, timedelta

# Channel scope follows the screenshots; routes without an explicit country are omitted.
DEFAULT_CHANNELS = [
    {'id':'usca-sea','name':'US/CA 海运','sites':['美国','加拿大'],'min_days':40,'max_days':50},
    {'id':'usca-rail','name':'US/CA 铁运','sites':['美国','加拿大'],'min_days':25,'max_days':35},
    {'id':'usca-air','name':'CA/US 空派','sites':['美国','加拿大'],'min_days':10,'max_days':15},
    {'id':'eu-sea','name':'EU 海运','sites':['德国'],'min_days':50,'max_days':60},
    {'id':'eu-rail','name':'EU 铁运','sites':['德国'],'min_days':30,'max_days':40},
    {'id':'eu-road','name':'欧洲卡航','sites':['德国'],'min_days':20,'max_days':30},
    {'id':'eu-air','name':'EU 空派','sites':['德国'],'min_days':10,'max_days':15},
    {'id':'uk-air','name':'UK FBA 空运','sites':['英国'],'min_days':7,'max_days':12},
    {'id':'uk-road','name':'UK 卡航','sites':['英国'],'min_days':20,'max_days':30},
    {'id':'uk-sea','name':'英国海运','sites':['英国'],'min_days':50,'max_days':60},
    {'id':'jp-sea','name':'JP 海运','sites':['日本'],'min_days':21,'max_days':30},
]

def separate_countries(channels):
    """Expose legacy shared routes as independent country records without losing values."""
    result = []
    for channel in channels:
        if len(channel['sites']) <= 1:
            result.append(channel)
        else:
            for site in channel['sites']:
                result.append({**channel, 'id': f"{channel['id']}:{site}", 'sites': [site]})
    return result

def compare_channels(item, result, params, channels, today=None):
    today = today or date.today()
    safety = result.get('safety_breach_date')
    shortage = result.get('shortage_date')
    if not result.get('timeline'):
        return []
    def assess(arrival, deadline):
        if not deadline: return '规划期内未出现'
        return '赶得及' if arrival <= date.fromisoformat(deadline) else '赶不及'
    output=[]
    for channel in channels:
        if item['site'] not in channel['sites']: continue
        earliest=today + timedelta(days=channel['min_days'] + params['receiving'])
        latest=today + timedelta(days=channel['max_days'] + params['receiving'])
        output.append({**channel,'earliest_available':earliest.isoformat(),'latest_available':latest.isoformat(),
            'safety_early':assess(earliest,safety),'safety_late':assess(latest,safety),
            'shortage_early':assess(earliest,shortage),'shortage_late':assess(latest,shortage)})
    return output
