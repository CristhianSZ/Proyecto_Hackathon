# Retiro de recursos AWS (después de la evaluación)

Región `us-east-2`. Conservar antes lo que haga falta (por ejemplo, exportar los informes de S3).

1. Panel: `aws amplify delete-app --region us-east-2 --app-id <ID de .amplify_app_id>`
2. API, Lambda y Cognito: `aws cloudformation delete-stack --region us-east-2 --stack-name silencio-skeleton`
3. Datos: el stack `silencio-storage` conserva el bucket y la tabla (`DeletionPolicy: Retain`). Para borrarlos:
   - Vaciar el bucket, incluidas versiones: `aws s3api list-object-versions` y `delete-objects`, o desde la consola ("Empty").
   - `aws s3api delete-bucket --bucket <BucketName>`
   - `aws dynamodb delete-table --table-name <TableName>`
   - `aws cloudformation delete-stack --region us-east-2 --stack-name silencio-storage`
4. Logs: `aws logs delete-log-group --log-group-name /aws/lambda/silencio-cero-api` (se borra con el stack si el grupo es del stack).
5. Comprobar en Cost Explorer que no quedan cargos al día siguiente.

Usuarios de demo: `aws cognito-idp admin-delete-user` (se borran junto con el pool al eliminar el stack).
