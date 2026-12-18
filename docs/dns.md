# Hybrid DNS

Use Route 53 Resolver inbound endpoints so on-premises resolvers can resolve `corp.internal` and PrivateLink names, and outbound endpoints with forwarding rules so VPC workloads resolve on-premises zones. Associate the private hosted zone with every spoke VPC and avoid split-horizon duplicates of the same name.
