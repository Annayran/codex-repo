package br.com.zaya.engineering.nexobutton.monitoring;

import com.google.gson.Gson;
import java.net.HttpURLConnection;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.ServiceLoader;
import java.io.OutputStream;

/** Hosting supplies a protected provider; no credentials in source, forms, logs, or ordinary JAR. */
public final class HttpFailureSink implements FailureTelemetry.Sink {
    public static final class DeliveryException extends java.io.IOException {
        private final String code;
        DeliveryException(String code){super(code);this.code=code;}
    }
    /** Only fixed codes, never exception messages, hosts, paths, payloads or credentials. */
    public static String failureCode(Throwable failure) {
        Throwable current=failure;
        for(int i=0;i<8&&current!=null;i++,current=current.getCause()) {
            if(current instanceof DeliveryException)return ((DeliveryException)current).code;
            if(current instanceof java.net.UnknownHostException)return "DNS";
            if(current instanceof javax.net.ssl.SSLException)return "TLS";
            if(current instanceof java.net.SocketTimeoutException)return "TIMEOUT";
            if(current instanceof java.net.ConnectException)return "CONEXAO";
        }
        return "TRANSPORTE_OU_RESPOSTA";
    }
    static String diagnostic(String stage,Throwable failure) {
        String known=failureCode(failure);
        if(!"TRANSPORTE_OU_RESPOSTA".equals(known))return known;
        String type=failure instanceof java.net.ProtocolException?"PROTOCOLO":
                failure instanceof java.net.SocketException?"SOCKET":
                failure instanceof java.io.IOException?"IO":
                failure instanceof com.google.gson.JsonParseException?"JSON":
                failure instanceof IllegalArgumentException?"ARGUMENTO":
                failure instanceof SecurityException?"PERMISSAO":"OUTRA";
        return stage+"_"+type;
    }
    static String receiptDiagnostic(com.google.gson.JsonObject receipt,boolean receiverMarker) {
        String prefix=receiverMarker?"RECIBO_NEXO":"RECIBO_ORIGEM_NAO_CONFIRMADA";
        if(receipt==null)return prefix+"_VAZIO";
        if(receipt.has("status")&&receipt.get("status").isJsonPrimitive()
                &&"ready".equals(receipt.get("status").getAsString()))return prefix+"_HEALTH";
        if(receipt.has("responseBody"))return prefix+"_ENVELOPE_RESPONSE_BODY";
        if(receipt.has("error"))return prefix+"_CAMPO_ERROR";
        if(receipt.has("status"))return prefix+"_CAMPO_STATUS";
        return prefix+"_SEM_ID";
    }
    public interface ProtectedConfiguration { Configuration load() throws Exception; }
    public static final class Configuration {
        public final String endpoint,principal,password,installationId;
        public Configuration(String endpoint,String principal,String password){this(endpoint,principal,password,null);}
        public Configuration(String endpoint,String principal,String password,String installationId){this.endpoint=endpoint;this.principal=principal;this.password=password;this.installationId=installationId;}
    }
    public void send(FailureTelemetry.Event event) throws Exception {
        Configuration config=loadConfiguration();
        if(config==null)return;
        deliver(event,config,500);
    }
    public static Configuration loadConfiguration() throws Exception {
        Configuration config=null;
        for(ProtectedConfiguration provider:ServiceLoader.load(ProtectedConfiguration.class,HttpFailureSink.class.getClassLoader())){config=provider.load();break;}
        return config;
    }
    public static void deliver(Object event,Configuration config,int timeout) throws Exception {
        String stage="CONFIGURACAO";
        HttpURLConnection connection=null;
        try {
        URI uri=URI.create(config.endpoint);
        if(!"https".equals(uri.getScheme())||uri.getUserInfo()!=null||uri.getFragment()!=null||uri.getQuery()!=null
                ||!"/monitoring/events".equals(uri.getPath())||config.principal==null||config.password==null)throw new IllegalArgumentException("Invalid monitoring configuration");
        stage="SERIALIZACAO";
        byte[] bytes=new com.google.gson.GsonBuilder().disableHtmlEscaping().create().toJson(event).getBytes(StandardCharsets.UTF_8);
        if(bytes.length>8192)throw new DeliveryException("PAYLOAD_MAIOR_8192");
        stage="ABERTURA_CONEXAO";
        connection=(HttpURLConnection)uri.toURL().openConnection();
            connection.setInstanceFollowRedirects(false);connection.setConnectTimeout(timeout);connection.setReadTimeout(timeout);
            connection.setRequestMethod("POST");connection.setDoOutput(true);connection.setFixedLengthStreamingMode(bytes.length);
            connection.setRequestProperty("Content-Type","application/json; charset=UTF-8");
            connection.setRequestProperty("Authorization","Basic "+Base64.getEncoder().encodeToString((config.principal+":"+config.password).getBytes(StandardCharsets.UTF_8)));
            stage="CONEXAO";
            try(OutputStream stream=connection.getOutputStream()){stage="ENVIO_CORPO";stream.write(bytes);}
            stage="RESPOSTA_HTTP";
            int status=connection.getResponseCode();if(status<200||status>=300)throw new DeliveryException("HTTP_"+status);
            stage="LEITURA_RECIBO";
            java.io.ByteArrayOutputStream response=new java.io.ByteArrayOutputStream();
            try(java.io.InputStream input=connection.getInputStream()) {
                byte[] buffer=new byte[512];int read;
                while((read=input.read(buffer))!=-1){if(response.size()+read>4096)throw new DeliveryException("RECIBO_MAIOR_4096");response.write(buffer,0,read);}
            }
            stage="VALIDACAO_RECIBO";
            String headerReceipt=connection.getHeaderField("X-Nexo-Issue-Id");
            if("collector-v1".equals(connection.getHeaderField("X-Nexo-Receiver"))&&headerReceipt!=null){
                java.util.UUID.fromString(headerReceipt);return;
            }
            com.google.gson.JsonObject receipt=new Gson().fromJson(new String(response.toByteArray(),StandardCharsets.UTF_8),com.google.gson.JsonObject.class);
            if(receipt==null||!receipt.has("issueId"))throw new DeliveryException(receiptDiagnostic(receipt,
                    "collector-v1".equals(connection.getHeaderField("X-Nexo-Receiver"))));
            java.util.UUID.fromString(receipt.get("issueId").getAsString());
        } catch(Exception failure) {throw new DeliveryException(diagnostic(stage,failure));}
        finally {if(connection!=null)connection.disconnect();}
    }
}
