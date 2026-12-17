variable "aws_region" {
  description = "AWS region to deploy resources in"
  type        = string
  default     = "us-east-1"

  validation {
    condition     = length(trimspace(var.aws_region)) > 0
    error_message = "aws_region must not be empty."
  }
}

variable "project_name" {
  description = "Project tag applied to all supported AWS resources"
  type        = string
  default     = "devops-pipeline"

  validation {
    condition     = length(trimspace(var.project_name)) > 0
    error_message = "project_name must not be empty."
  }
}

variable "environment" {
  description = "Environment tag applied to all supported AWS resources"
  type        = string
  default     = "demo"

  validation {
    condition     = length(trimspace(var.environment)) > 0
    error_message = "environment must not be empty."
  }
}

variable "vpc_cidr" {
  description = "CIDR block for the VPC"
  type        = string
  default     = "10.0.0.0/16"

  validation {
    condition = can(cidrnetmask(var.vpc_cidr)) && try(
      tonumber(split("/", var.vpc_cidr)[1]) >= 16 && tonumber(split("/", var.vpc_cidr)[1]) <= 28,
      false
    )
    error_message = "vpc_cidr must be a valid IPv4 CIDR with a prefix between /16 and /28."
  }
}

variable "public_subnet_cidrs" {
  description = "CIDR blocks for public subnets"
  type        = list(string)
  default     = ["10.0.1.0/24", "10.0.2.0/24"]

  validation {
    condition = length(var.public_subnet_cidrs) > 0 && length(var.public_subnet_cidrs) <= length(var.azs) && alltrue([
      for cidr in var.public_subnet_cidrs : can(cidrnetmask(cidr)) && try(
        tonumber(split("/", cidr)[1]) >= 16 && tonumber(split("/", cidr)[1]) <= 28,
        false
      )
    ])
    error_message = "Public subnet CIDRs must be valid IPv4 /16 to /28 networks, with no more entries than availability zones."
  }
}

variable "private_subnet_cidrs" {
  description = "CIDR blocks for private subnets"
  type        = list(string)
  default     = ["10.0.3.0/24", "10.0.4.0/24"]

  validation {
    condition = length(var.private_subnet_cidrs) > 0 && length(var.private_subnet_cidrs) <= length(var.azs) && alltrue([
      for cidr in var.private_subnet_cidrs : can(cidrnetmask(cidr)) && try(
        tonumber(split("/", cidr)[1]) >= 16 && tonumber(split("/", cidr)[1]) <= 28,
        false
      )
    ])
    error_message = "Private subnet CIDRs must be valid IPv4 /16 to /28 networks, with no more entries than availability zones."
  }
}

variable "azs" {
  description = "Availability zones to use"
  type        = list(string)
  default     = ["us-east-1a", "us-east-1b"]

  validation {
    condition     = length(var.azs) > 0 && alltrue([for az in var.azs : length(trimspace(az)) > 0]) && length(distinct(var.azs)) == length(var.azs)
    error_message = "azs must contain unique, non-empty availability zone names."
  }
}
