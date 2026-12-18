terraform {
  required_providers {
    kind = {
      source  = "tehcyx/kind"
      version = "~> 0.6"
    }
    helm = {
      source  = "hashicorp/helm"
      version = "~> 2.14"
    }
  }
}

resource "kind_cluster" "this" {
  name           = var.cluster_name
  wait_for_ready = true

  kind_config {
    kind        = "Cluster"
    api_version = "kind.x-k8s.io/v1alpha4"

    node {
      role = "control-plane"
    }
    node {
      role = "worker"
    }
  }
}

provider "helm" {
  kubernetes {
    config_path = kind_cluster.this.kubeconfig_path
  }
}

resource "helm_release" "kube_prometheus_stack" {
  name             = "kube-prometheus-stack"
  namespace        = "monitoring"
  create_namespace = true
  repository       = "https://prometheus-community.github.io/helm-charts"
  chart            = "kube-prometheus-stack"
  timeout          = 900
  values           = [file("${path.module}/values/prometheus-values.yaml"), file("${path.module}/values/prometheus-lite.yaml"), file("${path.module}/values/alertmanager-values.yaml")]
  depends_on       = [kind_cluster.this]
}

resource "helm_release" "loki_stack" {
  name       = "loki"
  namespace  = "monitoring"
  repository = "https://grafana.github.io/helm-charts"
  chart      = "loki-stack"
  wait       = false
  timeout    = 600
  values     = [file("${path.module}/values/loki-values.yaml")]
  depends_on = [helm_release.kube_prometheus_stack]
}

resource "helm_release" "argocd" {
  name             = "argocd"
  namespace        = "argocd"
  create_namespace = true
  repository       = "https://argoproj.github.io/argo-helm"
  chart            = "argo-cd"
  wait             = false
  timeout          = 900
  values           = [file("${path.module}/values/argocd-values.yaml")]
  depends_on       = [helm_release.loki_stack]
}

resource "helm_release" "argo_rollouts" {
  name             = "argo-rollouts"
  namespace        = "argo-rollouts"
  create_namespace = true
  repository       = "https://argoproj.github.io/argo-helm"
  chart            = "argo-rollouts"
  timeout          = 600
  depends_on       = [helm_release.argocd]

  set {
    name  = "dashboard.enabled"
    value = "true"
  }
}
