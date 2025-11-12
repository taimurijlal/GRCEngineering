Default Server 

┌────────────────────────────────────────────────────┐
│                 AWS Cloud Environment              │
│                                                    │
│  ┌──────────────────────────────────────────────┐  │
│  │             EC2 Instance (Default)           │  │
│  │----------------------------------------------│  │
│  │ • Publicly accessible (0.0.0.0/0 SSH)        │  │
│  │ • Default Security Group                     │  │
│  │ • Unencrypted EBS volume                     │  │
│  │ • No IAM Role                                │  │
│  │ • No tags or ownership metadata              │  │
│  │ • No monitoring or logging                   │  │
│  └──────────────────────────────────────────────┘  │
│                                                    │
│   ⚠️ Risks:                                        │
│   - Anyone can SSH into the instance               │
│   - Data unencrypted at rest                       │
│   - No visibility or audit evidence                │
│   - Fails ISO 27001 / SOC 2 / PCI DSS checks       │
└────────────────────────────────────────────────────┘

Secure Server 
┌──────────────────────────────────────────────────────────────────┐
│                      AWS Secure Environment                      │
│                                                                  │
│  ┌────────────────────────────┐      ┌────────────────────────┐  │
│  │       Internet Gateway     │──────│      Route Table       │  │
│  └────────────────────────────┘      └────────────────────────┘  │
│                 │                             │                  │
│                 ▼                             ▼                  │
│         ┌────────────────────────────────────────────┐           │
│         │             Public Subnet (10.0.1.0/24)    │           │
│         │---------------------------------------------│          │
│         │   ┌──────────────────────────────────────┐  │          │
│         │   │     EC2 Instance (Secure)            │  │          │
│         │   │--------------------------------------│  │          │
│         │   │ • Encrypted EBS         │  │          │
│         │   │ • Restricted SSH (203.0.113.0/24)    │  │          │
│         │   │ • Auto-created Key Pair (downloadable)        │  │          │
│         │   │ • Tagged: Owner, Classification, GRC │ │          │
│         │   │ •                                    │ │          │
│         │   └──────────────────────────────────────┘  │          │
│         │                     ▲                        │          │
│         │   ┌─────────────────┴────────────────────┐    │          │
│         │   │       Security Group (SSH only)      │    │          │
│         │   └──────────────────────────────────────┘    │          │
│         └────────────────────────────────────────────┘           │
│                                                                  │
│  ✅ Compliance & Security Controls:                              │
│  - ISO 27001 A.10.1 → EBS encryption                             │
│  - SOC 2 CC6.6 → Restricted network access                       │
│  - PCI DSS 3.4 → Data protection                                 │
│  - ISO 27001 A.8.1 → Asset tagging & accountability              │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
