from pyspark.sql import SparkSession
from pyspark.sql.functions import col, from_json
from pyspark.sql.types import (
    StructType,
    StructField,
    StringType,
    IntegerType,
    DoubleType,
    TimestampType,
)


spark = (
    SparkSession.builder
    .appName("KafkaToMinIO")
    .getOrCreate()
)


# MinIO / S3 configuration
hadoop_conf = spark._jsc.hadoopConfiguration()

hadoop_conf.set("fs.s3a.access.key", "minio")
hadoop_conf.set("fs.s3a.secret.key", "minio123")
hadoop_conf.set("fs.s3a.endpoint", "http://minio:9000")
hadoop_conf.set("fs.s3a.path.style.access", "true")
hadoop_conf.set(
    "fs.s3a.impl",
    "org.apache.hadoop.fs.s3a.S3AFileSystem",
)


# Kafka message schema
sale_schema = StructType([
    StructField("event_id", StringType(), False),
    StructField("event_time", StringType(), False),
    StructField("product_id", IntegerType(), False),
    StructField("product_name", StringType(), False),
    StructField("category", StringType(), False),
    StructField("price", DoubleType(), False),
    StructField("quantity", IntegerType(), False),
    StructField("customer_id", IntegerType(), False),
    StructField("country", StringType(), False),
])


# Read from Kafka
df = (
    spark.readStream
    .format("kafka")
    .option("kafka.bootstrap.servers", "kafka:9092")
    .option("subscribe", "product_sales")
    .option("startingOffsets", "earliest")
    .load()
)


# Convert Kafka value from binary to JSON string
df_json = df.selectExpr("CAST(value AS STRING) AS json_value")


# Parse JSON into columns
sales_df = (
    df_json
    .select(
        from_json(col("json_value"), sale_schema).alias("sale")
    )
    .select("sale.*")
)


# Write Parquet files to MinIO
query = (
    sales_df.writeStream
    .format("parquet")
    .option("path", "s3a://bucket/kafka_output")
    .option("checkpointLocation", "/tmp/kafka_to_minio_checkpoint")
    .outputMode("append")
    .start()
)


query.awaitTermination()