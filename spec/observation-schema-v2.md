# Wearable observation schema v2

The observation record keeps its existing fields and adds optional seller, availability, import, rank, and option details. Empty values mean the source did not provide the field; they do not imply a positive or negative finding.

| Canonical field | Meaning | Accepted source aliases |
| --- | --- | --- |
| `business_info` | Seller business identity or registration detail as shown by the source | `business_information`, `사업자정보` |
| `stock_status` | Availability state, including `sold_out` when explicitly shown | `재고` |
| `return_shipping_fee` | Return shipping fee | `return_fee`, `반품비` |
| `product_condition` | Item condition/status, such as new or refurbished | `product_status`, `상품상태` |
| `import_route` | Domestic/import route stated by the source | `import_path`, `수입경로` |
| `catalog_rank` | Product catalog ranking as shown by the source | `catalog_position`, `카탈로그순위` |
| `verification_level` | Evidence/verification strength stated by the source | `confidence_level`, `확인수준` |
| `option_details` | Selected product option details | `option_detail`, `옵션상세` |

The Pages data builder exports these fields in its public observation objects. Existing records without them export empty strings. Price comparison remains based on comparable price and the established channel and seller rules; catalog rank and purchase signals are public proxies, not sell-through or market share.

## Master CSV requirements

- `model_master.csv`: `product_key`, `model_name`, `short_name`, `variant`, `is_focus`, `active`
- `seller_master.csv`: `seller_key`, `channel_key`, `seller_name`, `seller_type`, `aliases`, `public_group`, `active`
- `channel_master.csv`: `channel_key`, `channel_name`, `channel_group`, `is_managed`, `is_external`, `public_group`, `active`

The dashboard publishing job reads model labels and seller/channel classification from these master files. Seller groups are `SOP`, `쿠팡`, `해외직구`, `비인증점`, and `삼성닷컴`.
