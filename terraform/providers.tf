terraform {
  required_version = ">= 1.9"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 5.16"
    }
  }
}

# The subscription ID comes from the ARM_SUBSCRIPTION_ID environment variable.
provider "azurerm" {
  features {}
}
