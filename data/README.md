# Data

**`sample_sales.csv`** is a synthetic dataset for *Kettle & Crema*, a made-up coffee-gear shop.
It has 10,490 order lines from Dec 2024 to Nov 2026, and the app loads it when no file is uploaded.

| Column | Description |
|---|---|
| `Order Date` | Date of the order (YYYY-MM-DD) |
| `Order ID` | Order number; one order can have several lines |
| `Customer ID` | Customer identifier |
| `Product` | Product name (12 products) |
| `Category` | Grinders, Kettles, Brewers, Accessories or Beans |
| `Region` | North, South, East or West |
| `Channel` | Online, Retail or Wholesale |
| `Sales Rep` | Rep responsible for the order |
| `Quantity` | Units on the line |
| `Unit Price` | List price per unit |
| `Discount` | Discount rate (0, 0.05 or 0.10) |
| `Revenue` | Line revenue after discount |
| `Unit Cost` | Cost per unit |

## Using your own data

Upload a CSV, TSV, Excel (`.xlsx`/`.xlsm`) or JSON file, or paste rows, in the app sidebar.
The file needs a header row, a **date** column, and either a **revenue** column or **quantity** and **unit price**.
All other columns are optional; the app adds the related analysis when they are present.
Columns are detected automatically and can be changed under **Column mapping**.
