
resource "aws_s3_bucket" "tf-demo-bucket" {
  bucket = var.bucket_name
  tags = var.tags
}

