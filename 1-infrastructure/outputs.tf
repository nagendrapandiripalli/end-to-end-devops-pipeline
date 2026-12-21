output "vpc_id" {
  description = "The ID of the VPC"
  value       = aws_vpc.main.id
}

output "public_subnet_ids" {
  description = "IDs of the public subnets"
  value       = aws_subnet.public[*].id
}

output "private_subnet_ids" {
  description = "IDs of the private subnets"
  value       = aws_subnet.private[*].id
}

output "public_route_table_id" {
  description = "ID of the route table associated with public subnets"
  value       = aws_route_table.public.id
}

output "private_route_table_id" {
  description = "Route table associated with private subnets"
  value       = aws_route_table.private.id
}

output "private_s3_endpoint_id" {
  description = "S3 gateway endpoint associated with the private route table"
  value       = aws_vpc_endpoint.private_s3.id
}

output "internet_gateway_id" {
  description = "The ID of the Internet Gateway"
  value       = aws_internet_gateway.main.id
}
