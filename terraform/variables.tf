variable "location" {
  description = "Azure region"
  type        = string
  default     = "italynorth"
}

variable "acr_name" {
  description = "Registry name: letters and digits only, unique across all of Azure"
  type        = string
  default     = "scanserviceamine05"
}

variable "node_size" {
  description = "VM size of the AKS node"
  type        = string
  default     = "Standard_D2as_v7"
}
