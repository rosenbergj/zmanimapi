#!/usr/bin/env -S python3 -u

import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from timezonefinder import TimezoneFinder
from convertdate import hebrew
import ephem
import json
import argparse

tf = TimezoneFinder()

def jewish_holiday(date, chagdays=1):
    if (chagdays != 1 and chagdays != 2):
        raise ValueError("chagdays must be 1 or 2")
    if (date[1] == 7 and date[2] < 3):
        # Rosh Hashanah
        return True
    if (date[1] == 7 and date[2] == 10):
        # Yom Kippur
        return True
    if (date[1] == 7 and date[2] == 15):
        # Sukkot, day 1
        return True
    if (date[1] == 7 and date[2] == 22):
        # Shemini Atzeret
        return True
    if (date[1] == 1 and date[2] == 15):
        # Pesach, day 1
        return True
    if (date[1] == 1 and date[2] == 21):
        # Pesach, day 7
        return True
    if (date[1] == 3 and date[2] == 6):
        # Shavuot
        return True
    if chagdays == 2:
        if (date[1] == 7 and date[2] == 16):
            # Sukkot, day 2
            return True
        if (date[1] == 7 and date[2] == 23):
            # Simchat Torah
            return True
        if (date[1] == 1 and date[2] == 16):
            # Pesach, day 2
            return True
        if (date[1] == 1 and date[2] == 22):
            # Pesach, day 8
            return True
        if (date[1] == 3 and date[2] == 7):
            # Shavuot, day 2
            return True
    return False

def hebrew_monthname(thedate):
    months = {True: ("", "Nisan", "Iyar", "Sivan", "Tammuz", "Av", "Elul", "Tishrei", "Heshvan", "Kislev", "Tevet", "Shevat", "Adar1", "Adar2"), False: ("", "Nisan", "Iyar", "Sivan", "Tammuz", "Av", "Elul", "Tishrei", "Heshvan", "Kislev", "Tevet", "Shevat", "Adar")}
    return months[hebrew.leap(thedate[0])][thedate[1]]

def hanukkah_day(date):
    if (date[1] == 9 and date[2] > 24):
        return date[2] - 24
    if (date[1] == 10 and date[2] < 4 and (hebrew.year_days(date[0]) % 10 == 3)):
        # This year, the 3rd of Tevet is still Hanukkah
        return date[2] + 5
    if (date[1] == 10 and date[2] < 3 and (hebrew.year_days(date[0]) % 10 != 3)):
        return date[2] + 6
    return 0

def omer_day(thedate):
    if hebrew_monthname(thedate) == "Nisan":
        return max(thedate[2]-15, 0)
    elif hebrew_monthname(thedate) == "Iyar":
        return thedate[2]+15
    elif hebrew_monthname(thedate) == "Sivan" and thedate[2] < 6:
        return thedate[2] + 44
    return 0

def do_the_things(lat, lon, chagdays=2, offset=None, at_datetime=None):
    tzname = tf.timezone_at(lng=lon, lat=lat)
    try:
        tz = ZoneInfo(tzname)
    except ZoneInfoNotFoundError:
        tz = ZoneInfo('UTC')

    if at_datetime is not None:
        if at_datetime.tzinfo is not None:
            now = at_datetime.astimezone(tz)
        else:
            now = at_datetime.replace(tzinfo=tz)
    else:
        now = datetime.datetime.now(tz=tz)
        if offset is not None:
            now += datetime.timedelta(minutes=offset)
    noon = datetime.datetime(year=now.year, month=now.month, day=now.day, hour=12, minute=30, tzinfo=tz)
    today = now.date()
    tomorrow = today + datetime.timedelta(days=1)

    # Get Hebrew calendar dates
    hebtoday = hebrew.from_gregorian(today.year, today.month, today.day)
    hebtomorrow = hebrew.from_gregorian(tomorrow.year, tomorrow.month, tomorrow.day)
    hebmonthtoday = hebrew_monthname(hebtoday)
    hebmonthtomorrow = hebrew_monthname(hebtomorrow)
    omertoday = omer_day(hebtoday)
    omertonight = omer_day(hebtomorrow)
    hanukkahtoday = hanukkah_day(hebtoday)
    hanukkahtonight = hanukkah_day(hebtomorrow)

    # Set up ephem info to determine sunset and nightfall
    # herenow = ephem.Observer()
    # herenow.lat, herenow.lon = lat*ephem.pi/180, lon*ephem.pi/180
    # herenow.date = ephem.Date(now.astimezone(datetime.timezone.utc))
    herenoon = ephem.Observer()
    herenoon.lat, herenoon.lon = lat*ephem.pi/180, lon*ephem.pi/180
    herenoon.date = ephem.Date(noon.astimezone(datetime.timezone.utc))
    sun = ephem.Sun()

    # Determine "set" and "dark" for today (may be in the past)
    try:
        todayrise_eph = herenoon.previous_rising(sun)
        todayrise = todayrise_eph.datetime().replace(tzinfo=datetime.timezone.utc).astimezone(tz)
        todayrise_txt = todayrise.isoformat(timespec='seconds')
        tonightset_eph = herenoon.next_setting(sun)
        tonightset = tonightset_eph.datetime().replace(tzinfo=datetime.timezone.utc).astimezone(tz)
        tonightset_txt = tonightset.isoformat(timespec='seconds')
    except ephem.NeverUpError:
        todayrise_txt = 'downallday'
        tonightset_txt = 'downallday'
    except ephem.AlwaysUpError:
        todayrise_txt = 'upallday'
        tonightset_txt = 'upallday'
    oldhorizon = herenoon.horizon
    oldpressure = herenoon.pressure
    herenoon.pressure = 0
    # All horizon math is from top of sun disk
    # We need to take into account sun's radius, averaging .266 degrees
    herenoon.horizon = "-8.233" # middle of sun 8.5 deg
    try:
        tonightdark_eph = herenoon.next_setting(sun)
        tonightdark = tonightdark_eph.datetime().replace(tzinfo=datetime.timezone.utc).astimezone(tz)
        tonightdark_txt = tonightdark.isoformat(timespec='seconds')
    except ephem.NeverUpError:
        tonightdark_txt = 'alwaysdark'
    except ephem.AlwaysUpError:
        tonightdark_txt = 'none'
    herenoon.horizon = oldhorizon
    herenoon.pressure = oldpressure

    # Status of sun, handle no-rise/no-set cases first
    if todayrise_txt == "upallday":
        sunnow = "up"
    elif (todayrise_txt == 'downallday' and (tonightdark_txt == 'alwaysdark' or tonightdark < now)):
        sunnow = "down"
    elif todayrise_txt == 'downallday':
        sunnow = "twilight"
    # normal cases
    elif todayrise > now:
        sunnow = "notyetup"
    elif tonightset > now:
        sunnow = "up"
    elif (tonightdark_txt == 'none' or tonightdark > now):
        sunnow = "twilight"
    else:
        sunnow = "down"

    # Is it Shabbat or a holiday?
    shabbat_or_holiday_today = (today.isoweekday() == 6)
    if (jewish_holiday(date=hebtoday, chagdays=chagdays)):
        shabbat_or_holiday_today = True
    shabbat_or_holiday_tonight = (today.isoweekday() == 5)
    if (jewish_holiday(date=hebtomorrow, chagdays=chagdays)):
        shabbat_or_holiday_tonight = True

    # Combine hebdate logic and shabbat/holiday logic with sun up/down logic
    if (sunnow == "notyetup" or sunnow == "up"):
        shabbat_or_holiday_now = shabbat_or_holiday_today
        hebrew_date_now = "{} {}, {}".format(hebtoday[2], hebmonthtoday, hebtoday[0])
        omernow = omertoday
        hanukkahnow = hanukkahtoday
    elif (sunnow == "down"):
        shabbat_or_holiday_now = shabbat_or_holiday_tonight
        hebrew_date_now = "{} {}, {}".format(hebtomorrow[2], hebmonthtomorrow, hebtomorrow[0])
        omernow = omertonight
        hanukkahnow = hanukkahtonight
    elif (sunnow == "twilight"):
        shabbat_or_holiday_now = (shabbat_or_holiday_today or shabbat_or_holiday_tonight)
        hebrew_date_now = "indeterminate"
        if omertoday > 0 and omertonight > 0:
            omernow = omertoday + 0.5
        else:
            omernow = 0
        if hanukkahtoday > 0 and hanukkahtonight > 0:
            hanukkahnow = hanukkahtoday + 0.5
        else:
            hanukkahnow = 0
    else:
        raise ValueError("How is the sun not up or down or twilight?")

    # time for output
    to_return = {}
    to_return["results"] = {
        "now": now.astimezone(tz).isoformat(timespec='seconds'),
        "sunrise": todayrise_txt,
        "sunset": tonightset_txt,
        "jewish_twilight_end": tonightdark_txt,
        "sun_now": sunnow,
        "hebrew_date_today": "{} {}, {}".format(hebtoday[2], hebmonthtoday, hebtoday[0]),
        "hebrew_date_tonight": "{} {}, {}".format(hebtomorrow[2], hebmonthtomorrow, hebtomorrow[0]),
        "hebrew_date_now": hebrew_date_now,
        "shabbat_or_yom_tov_today": shabbat_or_holiday_today,
        "shabbat_or_yom_tov_tonight": shabbat_or_holiday_tonight,
        "shabbat_or_yom_tov_now": shabbat_or_holiday_now,
    }
    if omertoday > 0:
        to_return["results"]["omer_today"] = omertoday
    if omertonight > 0:
        to_return["results"]["omer_tonight"] = omertonight
    if omernow > 0:
        to_return["results"]["omer_now"] = omernow
    if hanukkahtoday > 0:
        to_return["results"]["hanukkah_today"] = hanukkahtoday
    if hanukkahtonight > 0:
        to_return["results"]["hanukkah_tonight"] = hanukkahtonight
    if hanukkahnow > 0:
        to_return["results"]["hanukkah_now"] = hanukkahnow

    return json.dumps(to_return)

DOCS_URL = "https://github.com/rosenbergj/zmanimapi#readme"

SPEC_URL = "https://raw.githubusercontent.com/rosenbergj/zmanimapi/main/openapi.yaml"

def api_response(status, body):
    # body is a JSON string. The Link header (RFC 8288, rels from RFC 8631)
    # points API clients to the human-readable documentation and to the
    # OpenAPI description.
    return {
        'statusCode': status,
        'headers': {
            'Content-Type': 'application/json',
            'Link': '<{}>; rel="service-doc", <{}>; rel="service-desc"'.format(DOCS_URL, SPEC_URL),
        },
        'body': body
    }

def error_response(message, status=400):
    return api_response(status, json.dumps({"error": message, "documentation": DOCS_URL}))

def lambda_handler(event, context):
    # Syntax: https://github.com/donnieprakoso/boilerplate-aws-lambda-proxy-python3/blob/master/main.py
    # API Gateway sends null, not {}, when there are no query parameters
    query = event.get('queryStringParameters') or {}

    for name in ('lat', 'lon', 'chagdays'):
        if name not in query:
            return error_response("missing required parameter: {}".format(name))

    # The range checks are written so that NaN fails them too
    try:
        lat = float(query['lat'])
    except ValueError:
        lat = None
    if lat is None or not (-90 <= lat <= 90):
        return error_response("lat must be a number between -90 and 90")
    try:
        lon = float(query['lon'])
    except ValueError:
        lon = None
    if lon is None or not (-180 <= lon <= 180):
        return error_response("lon must be a number between -180 and 180")

    if query['chagdays'] not in ('1', '2'):
        return error_response("chagdays must be 1 or 2")
    chagdays = int(query['chagdays'])

    offset = None
    if "offset" in query:
        try:
            offset = int(query['offset'])
        except ValueError:
            return error_response("offset must be an integer number of minutes")

    at_datetime = None
    dt_param = query.get('datetime')
    at_param = query.get('at')
    if dt_param and at_param and dt_param != at_param:
        return error_response("datetime and at parameters conflict")
    datetime_str = dt_param or at_param
    if datetime_str:
        try:
            # A "+" in a query string decodes to a space, so put it back
            at_datetime = datetime.datetime.fromisoformat(datetime_str.replace(' ', '+'))
        except ValueError:
            return error_response("datetime (or at) must be an ISO 8601 timestamp")
    if offset is not None and at_datetime is not None:
        return error_response("offset and datetime parameters are mutually exclusive")

    try:
        output = do_the_things(lat=lat, lon=lon, chagdays=chagdays, offset=offset, at_datetime=at_datetime)
    except OverflowError:
        # The requested moment (or the day after it) is outside what datetime can represent
        return error_response("offset or datetime is out of the supported range")
    return api_response(200, output)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("-t", "--lat", help="latitude", type=float)
    parser.add_argument("-n", "--lon", help="longitude", type=float)
    parser.add_argument("-c", "--chagdays", help="how many days of chag", type=int, choices=[1, 2], default=2)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("-o", "--offset", help="calculate this many minutes from now", type=int)
    group.add_argument("-d", "--datetime", help="calculate for this ISO 8601 datetime", type=datetime.datetime.fromisoformat, dest="at_datetime")
    args = parser.parse_args()

    print(do_the_things(lat=args.lat, lon=args.lon, chagdays=args.chagdays, offset=args.offset, at_datetime=args.at_datetime))
