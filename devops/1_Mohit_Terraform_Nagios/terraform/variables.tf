variable "aws_region" {
  description = "AWS region for deployment (default Mumbai)"
  type        = string
  default     = "ap-south-1"
}

variable "environment" {
  description = "Environment identifier"
  type        = string
  default     = "production"
}

variable "vpc_cidr" {
  description = "CIDR block for the custom VPC"
  type        = string
  default     = "10.100.0.0/16"
  validation {
    condition     = can(cidrhost(var.vpc_cidr, 0))
    error_message = "VPC CIDR block must be a valid IPv4 CIDR notation (e.g., 10.100.0.0/16)."
  }
}

variable "subnet_1_cidr" {
  description = "CIDR block for Public Subnet 1 (Web Portal)"
  type        = string
  default     = "10.100.1.0/24"
  validation {
    condition     = can(cidrhost(var.subnet_1_cidr, 0))
    error_message = "Subnet 1 CIDR must be a valid IPv4 CIDR notation."
  }
}

variable "subnet_2_cidr" {
  description = "CIDR block for Public Subnet 2 (Nagios Server)"
  type        = string
  default     = "10.100.2.0/24"
  validation {
    condition     = can(cidrhost(var.subnet_2_cidr, 0))
    error_message = "Subnet 2 CIDR must be a valid IPv4 CIDR notation."
  }
}

variable "instance_type" {
  description = "EC2 instance type (Free tier eligible)"
  type        = string
  default     = "t2.micro"
}

variable "ubuntu_ami_id" {
  description = "Ubuntu 24.04 LTS AMI ID in ap-south-1 (Mumbai)"
  type        = string
  default     = "ami-0dee22c13ea7a9a67"
}

variable "key_name" {
  description = "SSH key pair name for EC2 access"
  type        = string
  default     = "int333-devops-key"
}

variable "admin_cidr" {
  description = "Administrator CIDR permitted for SSH and Nagios Web Console"
  type        = string
  default     = "0.0.0.0/0"
}
