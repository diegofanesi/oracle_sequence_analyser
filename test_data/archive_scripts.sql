-- Archive tables
CREATE TABLE archive_customers (
    customer_id NUMBER PRIMARY KEY,
    customer_name VARCHAR2(100),
    email VARCHAR2(100),
    archived_date DATE DEFAULT SYSDATE
);

-- Reuse the same sequence from different schema
INSERT INTO archive_customers (customer_id, customer_name, email)
SELECT seq_customer_id.NEXTVAL, customer_name, email
FROM customers
WHERE created_date < SYSDATE - 365;

