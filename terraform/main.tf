resource "azurerm_resource_group" "main" {
  name     = "rg-scan-service"
  location = var.location
}

resource "azurerm_container_registry" "main" {
  name                = var.acr_name
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  sku                 = "Basic"
  admin_enabled       = false # no shared password
}

resource "azurerm_kubernetes_cluster" "main" {
  name                = "aks-scan-service"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  dns_prefix          = "scan-service"
  sku_tier            = "Free"

  default_node_pool {
    name            = "default"
    node_count      = 1
    vm_size         = var.node_size
    os_disk_size_gb = 32

    # Azure sets this default; declaring it avoids a permanent diff.
    upgrade_settings {
      max_surge = "10%"
    }
  }

  node_provisioning_profile {
    mode = "Manual" # we choose the nodes, Azure does not add any
  }

  identity {
    type = "SystemAssigned"
  }

  # Without a network policy engine, our NetworkPolicies would be ignored.
  network_profile {
    network_plugin      = "azure"
    network_plugin_mode = "overlay"
    network_data_plane  = "cilium"
    network_policy      = "cilium"
  }
}

# Let the AKS nodes pull images from the registry, and nothing more.
resource "azurerm_role_assignment" "aks_acr_pull" {
  scope                = azurerm_container_registry.main.id
  role_definition_name = "AcrPull"
  principal_id         = azurerm_kubernetes_cluster.main.kubelet_identity[0].object_id
}
