# Input variable definitions

variable "bucket_name" {
  description = "Name of the bucket"
  type        = string
}

variable "tags" {
  description = "Default tags to set on module resources."
  type        = map(string)
  default     = {}
}
