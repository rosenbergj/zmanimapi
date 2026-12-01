# Zmanim API

## Query parameters

The API currently lives at [https://api.zmanapi.com/](https://api.zmanapi.com/).

| Parameter | Required | Value |
|-------|-------|-------|
| `lat` | yes | latitude in degrees<br/>(Positive = North, Negative = South) |
| `lon` | yes | longitude in degrees<br/> (Positive = East, Negative = West) |
| `chagdays` | yes | How many days of yom tov for Sukkot/Pesach/Shavuot<br/>(Must be 1 or 2) |
| `offset` | no | How many minutes before (negative) or after (positive) right now we should pretend to be |
| `datetime` (or `at`) | no | ISO8601 timestamp at which we should pretend to be, either in a specified timezone, or target location's timezone if unspecified (note: mutually exclusive with `offset`) |

## Response

A successful call will result in HTTP 200, with the response body consisting of a JSON object, with all interesting values inside the "results" object, much like with api.sunrise-sunset.org.

All times are in ISO8601 format, with a time zone included that has been predicted from the specified latitude and longitude.

| Item | Meaning | Possible values | Notes |
|-------|-------|-------|-------|
| now | time now | ISO8601 datetime | |
| sunrise | time of today's sunrise | ISO8601 datetime, `"upallday"`, or `"downallday"` | may be in past or future |
| sunset | time of today's sunset | ISO8601 datetime, `"upallday"`, or `"downallday"` | may be in past or future |
| jewish_twilight_end | time of today's nightfall, when sun is 8.5 degrees below the horizon in the evening | ISO8601 datetime, `"none"`, or `"alwaysdark"` | may be in past or future |
| sun_now | current position of sun | `"notyetup"`, `"up"`, `"twilight"`, or `"down"` | `"twilight"` always indicates post-sunset, never pre-sunrise. Also, see "Polar Notes" below. |
| hebrew_date_today | the date on the Hebrew calendar of today before sunset | `"DD Monthname, YYYY"` | Months are all 1 word; Adar is rendered as "Adar" or "Adar1" or "Adar2" |
| hebrew_date_tonight | the date on the Hebrew calendar of tonight after nightfall | `"DD Monthname, YYYY"` | Months are all 1 word; Adar is rendered as "Adar" or "Adar1" or "Adar2" |
| hebrew_date_now | the date on the Hebrew calendar as of now | `"DD Monthname, YYYY"`, or `"indeterminate"` during twilight | Months are all 1 word; Adar is rendered as "Adar" or "Adar1" or "Adar2" |
| shabbat_or_yom_tov_today | whether it is either shabbat or yom tov today before sunset | `true` or `false` | |
| shabbat_or_yom_tov_tonight | whether it is either shabbat or yom tov tonight after nightfall | `true` or `false` | |
| shabbat_or_yom_tov_now | whether it is either shabbat or yom tov right now | `true` or `false` | `true` during twilight at either start or end of shabbat / yom tov |
| hanukkah_today | the Hanukkah day count for today before sunset | integer 1-8 or missing | missing if not during Hanukkah |
| hanukkah_tonight | the Hanukkah day count for tonight after nightfall | integer 1-8 or missing | missing if not during Hanukkah |
| hanukkah_now | the Hanukkah day count for right now | number 1-8 or missing | missing if not during Hanukkah; a "half" number such as 6.5 if between sunset and nightfall in the middle of Hanukkah |
| omer_today | the omer count for today before sunset | integer 1-49 or missing | missing if not during the omer |
| omer_tonight | the omer count for tonight after nightfall | integer 1-49 or missing | missing if not during the omer |
| omer_now | the omer count for right now | number 1-49 or missing | missing if not during the omer; a "half" number such as 20.5 if between sunset and nightfall in the middle of the omer |

## Errors

A request with a missing or invalid parameter gets HTTP 400 and a JSON body with two keys: `error`, a description of the problem, and `documentation`, the URL of this README.

```json
{
  "error": "lat must be a number between -90 and 90",
  "documentation": "https://github.com/rosenbergj/zmanimapi#readme"
}
```

The checks are:

- `lat` must be a number from -90 to 90, and `lon` a number from -180 to 180.
- `chagdays` must be exactly `1` or `2`.
- `offset` must be an integer.
- `datetime` (or `at`) must be an ISO8601 timestamp. If both are given, they must be identical.
- `offset` can't be combined with `datetime`/`at`.
- The resulting date must be one Python's `datetime` can represent (years 1 through 9999).

Some errors come from API Gateway before the API's own code runs: a missing `lat`, `lon` or `chagdays` (400), an unknown path or method (404), too many requests (429), or a failure in the API itself (5xx). Those have the same `error` and `documentation` keys, plus a `message` key that repeats the `error` text:

```json
{
  "message": "Missing required request parameters: [chagdays]",
  "error": "Missing required request parameters: [chagdays]",
  "documentation": "https://github.com/rosenbergj/zmanimapi#readme"
}
```

## Finding this documentation

A machine-readable description of the API is in [`openapi.yaml`](openapi.yaml), in [OpenAPI 3.1](https://spec.openapis.org/oas/v3.1.0) format. It covers the parameters, the response and the errors described here.

Every response, success or error, has a `Link` header pointing to this README and to the OpenAPI file, using the `service-doc` and `service-desc` relations from [RFC 8631](https://www.rfc-editor.org/rfc/rfc8631):

```
Link: <https://github.com/rosenbergj/zmanimapi#readme>; rel="service-doc", <https://raw.githubusercontent.com/rosenbergj/zmanimapi/main/openapi.yaml>; rel="service-desc"
```

The two URLs are set in both `zmanimapi.py` and `terraform/infra.tf`.

Responses are sent with `Content-Type: application/json`.

## Example

Request: `https://api.zmanapi.com/?lat=38.898&lon=-77.037&chagdays=1`

Response:

```json
{
  "results": {
    "now": "2022-04-21T11:10:37-04:00",
    "sunrise": "2022-04-21T06:22:54-04:00",
    "sunset": "2022-04-21T19:51:22-04:00",
    "jewish_twilight_end": "2022-04-21T20:33:00-04:00",
    "sun_now": "up",
    "hebrew_date_today": "20 Nisan, 5782",
    "hebrew_date_tonight": "21 Nisan, 5782",
    "hebrew_date_now": "20 Nisan, 5782",
    "shabbat_or_yom_tov_today": false,
    "shabbat_or_yom_tov_tonight": true,
    "shabbat_or_yom_tov_now": false,
    "omer_today": 5,
    "omer_tonight": 6,
    "omer_now": 5
  }
}
```

## Polar Notes

Close enough to the poles, during summer in that hemisphere, the value of `jewish_twilight_end` may be "none". In this case, the Hebrew date might be "indeterminate" from sunset until the end of the day, local time. If the script also couldn't determine your local time zone, it uses UTC. The combination of these two things might produce really weird results.

Here are some other details about values returned in areas that are particularly far north or south:

| Situation                                                                                               | Values                                                                                                                                                                                                                    |
|---------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Summer, sun does not set                                                                                | `sunrise`: "upallday"<br/> `sunset`: "upallday"<br/> `jewish_twilight_end`: "none"<br/> `sun_now`: "up"<br/> `hebrew_date_now`: always today's date, never tonight's date                                                 |
| Summer, sun does set but it never gets dark enough to see 3 stars                                       | `jewish_twilight_end`: "none"<br/> `sun_now`: changes from "twilight" to "notyetup" at midnight local time, never "down" (see note below)<br/> `hebrew_date_now`: always today's date or "indeterminate", never tonight's date |
| Winter, sun never rises but it does get high enough to prevent seeing 3 stars                           | `sunrise`: "downallday"<br/> `sunset`: "downallday"<br/> `jewish_twilight_end`: (the usual time)<br/> `sun_now`: "twilight" all morning/day, then "down"<br/> `hebrew_date_now`: always "indeterminate" or tonight's date |
| Winter, sun never rises or even gets high enough to prevent seeing 3 stars                              | `sunrise`: "downallday"<br/> `sunset`: "downallday"<br/> `jewish_twilight_end`: "alwaysdark"<br/> `sun_now`: "down"<br/> `hebrew_date_now`: always tonight's date!                                                              |

Note: A day's sunset is defined as the next sunset after noon that day, assuming there is one in the next 24 hours or so. Similarly, a day's sunrise is defined as the last sunrise before noon that day, if it was in the previous 24 hours or so. That means, for example, that on July 27, 2021, in Tromsø, Norway, when the sun sets at 12:09am, rises at 1:32am, and sets again at 11:56pm, we do not count the 12:09am setting as that day's sunset. Therefore, we will incorrectly report that the sun is "notyetup" between midnight and 1:32am that day.

## Execution Notes

Tested in python 3.13.

## Development

Dependencies are managed with [uv](https://docs.astral.sh/uv/). `pyproject.toml` pins Python to 3.13 to match the Lambda runtime, and `uv.lock` records exact versions. Run locally with `uv run zmanimapi.py ...`; change dependencies with `uv add` / `uv remove` / `uv lock --upgrade-package <name>`.

The command line skips the API's parameter validation, which lives in `lambda_handler`. To test that, call the handler with a fake API Gateway event:

```
uv run python -c 'import zmanimapi; print(zmanimapi.lambda_handler({"queryStringParameters": {"lat": "abc", "lon": "-75", "chagdays": "1"}}, None))'
```

`openapi.yaml` is written by hand, so a change to the parameters, the response fields or the errors needs a matching change there. Check the file with `uvx openapi-spec-validator openapi.yaml`.

## Infrastructure

The API Gateway setup, the Lambda function's configuration and the deploy role are in `terraform/`. Pushing to `main` deploys only the Python code and the dependency layer; a change under `terraform/` takes effect when someone runs `terraform apply` there by hand.

API Gateway changes also need a new deployment of the `production` stage before they go live. `aws_api_gateway_deployment.api` has a `triggers` hash over the request validator, method, integration and gateway responses, so `terraform apply` makes that deployment whenever one of them changes. A new API Gateway resource has to be added to that list.

API Gateway writes an access log line for every request, including ones it rejects before the Lambda runs, to the `/aws/apigateway/zmanim-api-access` log group (kept 365 days). Each line has the source IP, user agent, domain, path, status and error type. Stage settings like this apply without a new deployment. The Lambda logs nothing itself, so these access logs are the only record of who calls the API.

## Building the dependency layer

Third-party packages come from the `Zmanim-API-dependencies` Lambda layer, not the function zip. The deploy workflow rebuilds and publishes the layer automatically on any push to `main` that changes `uv.lock`, `pyproject.toml`, or `build-layer.sh`, then points the function at the new version before deploying the code. Running the workflow manually (Actions → deploy-py-lambda → Run workflow) always rebuilds and publishes the layer. The change check only compares against the previous push, so if a layer run fails, the next push won't retry it: use "Re-run failed jobs" for a transient failure, or push the fix and then Run workflow if the workflow itself was broken. Terraform ignores the function's `layers` after creation (the version in `terraform/infra.tf` is only the initial one), so `terraform apply` won't roll it back.

To build the layer locally for inspection, run `./build-layer.sh`, which produces `build/layer.zip`. As of October 2026 the zip is about 49MB, just under Lambda's 50MB direct-upload limit; the workflow publishes via S3, so that limit doesn't apply there.
