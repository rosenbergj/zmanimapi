resource "aws_s3_bucket" "lambda_packages" {
  bucket = var.s3_bucket_name
}

resource "aws_iam_role" "lambda_exec" {
  name = "ZmanimAPI-role-2b8cuuvq"
  path = "/service-role/"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy_attachment" "lambda_exec_basic" {
  role       = aws_iam_role.lambda_exec.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_cloudwatch_log_group" "lambda" {
  name = "/aws/lambda/${var.lambda_function_name}"
}

resource "aws_lambda_function" "api" {
  function_name                  = var.lambda_function_name
  role                           = aws_iam_role.lambda_exec.arn
  handler                        = "zmanimapi.lambda_handler"
  runtime                        = "python3.13"
  timeout                        = 10
  s3_bucket                      = aws_s3_bucket.lambda_packages.bucket
  s3_key                         = "lambda.zip"
  layers                         = ["arn:aws:lambda:us-east-1:${data.aws_caller_identity.current.account_id}:layer:Zmanim-API-dependencies:42"]
  reserved_concurrent_executions = 5

  lifecycle {
    # Code and dependency layer are deployed by GitHub Actions, not Terraform.
    ignore_changes = [s3_bucket, s3_key, layers]
  }
}

resource "aws_api_gateway_rest_api" "api" {
  name = "Zmanim API"

  endpoint_configuration {
    types = ["REGIONAL"]
  }
}

resource "aws_api_gateway_request_validator" "query_params" {
  rest_api_id                 = aws_api_gateway_rest_api.api.id
  name                        = "Validate query string parameters and headers"
  validate_request_parameters = true
}

resource "aws_api_gateway_method" "root_get" {
  rest_api_id          = aws_api_gateway_rest_api.api.id
  resource_id          = aws_api_gateway_rest_api.api.root_resource_id
  http_method          = "GET"
  authorization        = "NONE"
  request_validator_id = aws_api_gateway_request_validator.query_params.id

  request_parameters = {
    "method.request.querystring.chagdays" = true
    "method.request.querystring.lat"      = true
    "method.request.querystring.lon"      = true
  }
}

resource "aws_api_gateway_integration" "root_get" {
  rest_api_id             = aws_api_gateway_rest_api.api.id
  resource_id             = aws_api_gateway_rest_api.api.root_resource_id
  http_method             = aws_api_gateway_method.root_get.http_method
  integration_http_method = "POST"
  type                    = "AWS_PROXY"
  uri                     = aws_lambda_function.api.invoke_arn
  content_handling        = "CONVERT_TO_TEXT"
}

# Errors that API Gateway generates itself never reach the Lambda: missing required
# parameters (400), unknown paths (403), throttling (429), a crashed Lambda (502).
# These give them the same "error" and "documentation" keys and Link header that
# the Lambda's own errors have. "message" is API Gateway's original key, kept for
# existing clients.
locals {
  docs_url = "https://github.com/rosenbergj/zmanimapi#readme"
  spec_url = "https://raw.githubusercontent.com/rosenbergj/zmanimapi/main/openapi.yaml"

  gateway_error_template = "{\"message\": $context.error.messageString, \"error\": $context.error.messageString, \"documentation\": \"${local.docs_url}\"}"

  not_found_message = "Not found. The only endpoint is GET / with query parameters."

  gateway_error_headers = {
    # A static header value has to be wrapped in single quotes
    "gatewayresponse.header.Link" = "'<${local.docs_url}>; rel=\"service-doc\", <${local.spec_url}>; rel=\"service-desc\"'"
  }
}

resource "aws_api_gateway_gateway_response" "default_4xx" {
  rest_api_id   = aws_api_gateway_rest_api.api.id
  response_type = "DEFAULT_4XX"

  response_templates  = { "application/json" = local.gateway_error_template }
  response_parameters = local.gateway_error_headers
}

resource "aws_api_gateway_gateway_response" "default_5xx" {
  rest_api_id   = aws_api_gateway_rest_api.api.id
  response_type = "DEFAULT_5XX"

  response_templates  = { "application/json" = local.gateway_error_template }
  response_parameters = local.gateway_error_headers
}

# API Gateway reports an unknown path or method as 403 "Missing Authentication
# Token", which is misleading for an API with no authentication. Make it a 404.
resource "aws_api_gateway_gateway_response" "not_found" {
  rest_api_id   = aws_api_gateway_rest_api.api.id
  response_type = "MISSING_AUTHENTICATION_TOKEN"
  status_code   = "404"

  response_templates = {
    "application/json" = jsonencode({
      message       = local.not_found_message
      error         = local.not_found_message
      documentation = local.docs_url
    })
  }
  response_parameters = local.gateway_error_headers
}

resource "aws_api_gateway_deployment" "api" {
  rest_api_id = aws_api_gateway_rest_api.api.id

  # API Gateway changes only go live when the stage gets a new deployment. A change
  # to anything listed here replaces the deployment, which does that.
  triggers = {
    redeployment = sha1(jsonencode([
      aws_api_gateway_request_validator.query_params,
      aws_api_gateway_method.root_get,
      aws_api_gateway_integration.root_get,
      aws_api_gateway_gateway_response.default_4xx,
      aws_api_gateway_gateway_response.default_5xx,
      aws_api_gateway_gateway_response.not_found,
    ]))
  }

  lifecycle {
    create_before_destroy = true
  }
}

resource "aws_api_gateway_stage" "production" {
  rest_api_id   = aws_api_gateway_rest_api.api.id
  deployment_id = aws_api_gateway_deployment.api.id
  stage_name    = "production"

  # One JSON line per request, including ones API Gateway rejects before the Lambda
  # (404s, missing parameters, throttling). Stage settings apply without a new
  # deployment. Values are all quoted because a missing one is logged as "-".
  access_log_settings {
    destination_arn = aws_cloudwatch_log_group.api_access.arn
    format = jsonencode({
      requestId    = "$context.requestId"
      time         = "$context.requestTime"
      ip           = "$context.identity.sourceIp"
      userAgent    = "$context.identity.userAgent"
      domain       = "$context.domainName"
      method       = "$context.httpMethod"
      path         = "$context.path"
      status       = "$context.status"
      errorType    = "$context.error.responseType"
      latencyMs    = "$context.responseLatency"
      responseSize = "$context.responseLength"
    })
  }

  depends_on = [aws_api_gateway_account.this]
}

# Access logs. At this API's volume (about 1 MB a month) this stays well inside
# CloudWatch Logs' always-free 5 GB; the retention period keeps storage from growing.
resource "aws_cloudwatch_log_group" "api_access" {
  name              = "/aws/apigateway/zmanim-api-access"
  retention_in_days = 365
}

# API Gateway can only write logs through an account-wide (per-region) role.
resource "aws_iam_role" "apigw_cloudwatch" {
  name = "APIGatewayCloudWatchLogs"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "apigateway.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy_attachment" "apigw_cloudwatch" {
  role       = aws_iam_role.apigw_cloudwatch.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonAPIGatewayPushToCloudWatchLogs"
}

resource "aws_api_gateway_account" "this" {
  cloudwatch_role_arn = aws_iam_role.apigw_cloudwatch.arn
  depends_on          = [aws_iam_role_policy_attachment.apigw_cloudwatch]
}

resource "aws_api_gateway_method_settings" "all" {
  rest_api_id = aws_api_gateway_rest_api.api.id
  stage_name  = aws_api_gateway_stage.production.stage_name
  method_path = "*/*"

  settings {
    throttling_burst_limit = 5
    throttling_rate_limit  = 10
  }
}

resource "aws_lambda_permission" "apigw" {
  statement_id  = "6bd11508-09f7-4098-aaa8-9e9071dbb08f"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.api.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_api_gateway_rest_api.api.execution_arn}/*/GET/"
}

data "aws_acm_certificate" "api" {
  domain   = "*.amishabbatornot.com"
  statuses = ["ISSUED"]
}

resource "aws_api_gateway_domain_name" "zmanapi" {
  domain_name              = "api.zmanapi.com"
  regional_certificate_arn = data.aws_acm_certificate.api.arn
  security_policy          = "TLS_1_2"

  endpoint_configuration {
    types = ["REGIONAL"]
  }
}

resource "aws_api_gateway_domain_name" "zmanimapi" {
  domain_name              = "api.zmanimapi.com"
  regional_certificate_arn = data.aws_acm_certificate.api.arn
  security_policy          = "TLS_1_2"

  endpoint_configuration {
    types = ["REGIONAL"]
  }
}

resource "aws_api_gateway_domain_name" "amishabbatornot" {
  domain_name              = "api.amishabbatornot.com"
  regional_certificate_arn = data.aws_acm_certificate.api.arn
  security_policy          = "TLS_1_2"

  endpoint_configuration {
    types = ["REGIONAL"]
  }
}

resource "aws_api_gateway_base_path_mapping" "zmanapi" {
  domain_name = aws_api_gateway_domain_name.zmanapi.domain_name
  api_id      = aws_api_gateway_rest_api.api.id
  stage_name  = aws_api_gateway_stage.production.stage_name
}

resource "aws_api_gateway_base_path_mapping" "zmanimapi" {
  domain_name = aws_api_gateway_domain_name.zmanimapi.domain_name
  api_id      = aws_api_gateway_rest_api.api.id
  stage_name  = aws_api_gateway_stage.production.stage_name
}

resource "aws_api_gateway_base_path_mapping" "amishabbatornot" {
  domain_name = aws_api_gateway_domain_name.amishabbatornot.domain_name
  api_id      = aws_api_gateway_rest_api.api.id
  stage_name  = aws_api_gateway_stage.production.stage_name
}
