package br.com.zaya.engineering.nexobutton.monitoring;

import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

public final class ScheduledLogChecks {
    private static Path root;
    private static final class Fixture {
        final Path log,checkpoint;final List<IncrementalLogCollector.LogEvent> events=new ArrayList<IncrementalLogCollector.LogEvent>();
        boolean focused;
        Fixture()throws Exception {this("ERROR old error before activation\n");}
        Fixture(String initial)throws Exception {
            Path dir=Files.createDirectory(root.resolve(UUID.randomUUID().toString()));log=dir.resolve("server.log");checkpoint=dir.resolve("state/checkpoint.json");
            Files.write(log,initial.getBytes(StandardCharsets.UTF_8));tick(false);
        }
        void append(String text)throws Exception{Files.write(log,text.getBytes(StandardCharsets.UTF_8),StandardOpenOption.APPEND);}
        IncrementalLogCollector.Result tick(final boolean fail)throws Exception {
            IncrementalLogCollector collector=new IncrementalLogCollector();
            IncrementalLogCollector.Delivery delivery=new IncrementalLogCollector.Delivery(){
                public void send(IncrementalLogCollector.LogEvent e)throws Exception{if(fail)throw new java.io.IOException("offline");events.add(e);}};
            return focused?collector.tickFocused(log,checkpoint,"test-identity",delivery):collector.tick(log,checkpoint,"test-identity",delivery);
        }
    }
    private static void require(boolean value,String message){if(!value)throw new AssertionError(message);}
    public static void main(String[] args)throws Exception {
        root=Paths.get(System.getProperty("nexo.test.dir"));Files.createDirectories(root);
        require("DNS".equals(HttpFailureSink.failureCode(new java.net.UnknownHostException("SECRET_HOST"))),"Safe DNS code");
        require("TLS".equals(HttpFailureSink.failureCode(new javax.net.ssl.SSLException("SECRET_CERT"))),"Safe TLS code");
        require("HTTP_401".equals(HttpFailureSink.failureCode(new HttpFailureSink.DeliveryException("HTTP_401"))),"Safe HTTP code");
        require("CONEXAO_IO".equals(HttpFailureSink.diagnostic("CONEXAO",new java.io.IOException("SECRET_PROXY"))),"Transport stage without sensitive message");
        require("VALIDACAO_RECIBO_JSON".equals(HttpFailureSink.diagnostic("VALIDACAO_RECIBO",(Throwable)Class.forName("com.google.gson.JsonSyntaxException").getConstructor(String.class).newInstance("SECRET_BODY"))),"Receipt stage without body");
        Fixture f=new Fixture();require(f.events.isEmpty(),"Initial history must be skipped");
        f.append("2026-10-15 15:00:00,000 INFO normal\n2026-10-15 15:00:01,000 WARN harmless\nORA-20101: warning context\n"
                +"2026-10-15 15:00:02,000 ERROR Produto 19001 não está ativo\njava.sql.SQLException: ORA-20101: bloqueado\npassword=secret\nuser@example.org 123.456.789-00\n"
                +"2026-10-15 15:00:03,000 INFO done\n");
        require(f.tick(false).bytesRead<=65536,"Read budget");require(f.events.size()==1,"Only ERROR record, no WARN or initial history");
        require("PRODUCT_INACTIVE".equals(f.events.get(0).category),"Category");
        require(!f.events.get(0).logExcerpt.contains("secret")&&!f.events.get(0).logExcerpt.contains("user@example.org")
                &&!f.events.get(0).logExcerpt.contains("123.456.789-00"),"Redaction");f.tick(false);require(f.events.size()==1,"No repeat on quiet poll");

        Fixture partial=new Fixture();partial.append("ERROR Produto não está ati");partial.tick(false);require(partial.events.isEmpty(),"Partial line");
        partial.append("vo\njava.lang.IllegalStateException: fail\n");partial.tick(false);require(partial.events.isEmpty(),"Keep open record for continuation");
        partial.tick(false);require(partial.events.size()==1,"Quiet record flushed");
        Fixture baselinePartial=new Fixture("ERROR old partial");baselinePartial.append(" tail\nERROR new failure\nINFO end\n");baselinePartial.tick(false);
        require(baselinePartial.events.size()==1&&!baselinePartial.events.get(0).logExcerpt.contains("old partial"),"Initial partial record skipped");
        try(java.nio.channels.FileChannel channel=java.nio.channels.FileChannel.open(partial.checkpoint.resolveSibling("checkpoint.json.lock"),StandardOpenOption.WRITE);
            java.nio.channels.FileLock lock=channel.lock()) {require(partial.tick(false).overlap,"Concurrent invocation skips same checkpoint");}

        Fixture offline=new Fixture();offline.append("ERROR quantidade entregue inválida\nINFO end\n");
        IncrementalLogCollector.Result offlineResult=offline.tick(true);
        require(offlineResult.pending==1&&"TRANSPORTE_OU_RESPOSTA".equals(offlineResult.failureCode),"Persistent pending queue and safe failure");String pending=new String(Files.readAllBytes(offline.checkpoint),StandardCharsets.UTF_8);
        require(pending.contains("DELIVERED_QTY"),"Pending checkpoint");offline.tick(false);require(offline.events.size()==1,"Restart retries pending");
        offline.tick(false);require(offline.events.size()==1,"Acknowledged event not repeated");
        boolean wrongTarget=false;try{new IncrementalLogCollector().tick(offline.log,offline.checkpoint,"other-identity",e->{throw new AssertionError("Wrong recipient");});}
        catch(java.io.IOException expected){wrongTarget=true;}require(wrongTarget,"Identity change must stop collector");

        Fixture rotated=new Fixture();rotated.append("ERROR alpha failure\nINFO done\n");rotated.tick(false);
        Files.move(rotated.log,rotated.log.resolveSibling("server.log.1"));Files.write(rotated.log,"ERROR bravo failure\nINFO end\n".getBytes(StandardCharsets.UTF_8));
        require(rotated.tick(false).rotations==1,"Rename rotation");require(rotated.events.size()==2,"Rotated file new failure");
        Files.write(rotated.log,"ERROR delta failure\nINFO end\n".getBytes(StandardCharsets.UTF_8));
        require(rotated.tick(false).rotations==2,"Same-length rewrite detected by anchor");require(rotated.events.size()==3,"Rewritten file read");

        Fixture huge=new Fixture();char[] chars=new char[100000];Arrays.fill(chars,'x');huge.append(new String(chars)+"\nERROR java.lang.RuntimeException: bounded\nINFO end\n");
        require(huge.tick(false).bytesRead<=65536,"Long line bounded");huge.tick(false);require(huge.events.size()==1,"Discard long line and resume");

        Fixture queued=new Fixture();for(int i=0;i<25;i++)queued.append("ERROR failure "+i+"\n");queued.append("INFO end\n");
        require(queued.tick(true).pending==10,"Queue limit and source backpressure");
        for(int i=0;i<12;i++)queued.tick(false);
        Set<String> ids=new HashSet<String>();for(IncrementalLogCollector.LogEvent e:queued.events)ids.add(e.eventId);
        require(queued.events.size()==25&&ids.size()==25,"Drain backlog without lost or repeated records");

        Fixture self=new Fixture();self.append("ERROR collector issue\nat br.com.zaya.engineering.nexobutton.monitoring.ScheduledLogMonitor.onTime\nINFO end\n");
        self.tick(false);require(self.events.isEmpty(),"Self feedback suppressed");
        Files.write(self.checkpoint,"{bad".getBytes(StandardCharsets.UTF_8));boolean corrupt=false;
        try{self.tick(false);}catch(Exception expected){corrupt=true;}require(corrupt,"Corrupt state must not silently reset cursor");
        Fixture focused=new Fixture();focused.focused=true;
        StringBuilder noise=new StringBuilder();for(int i=0;i<20000;i++)noise.append("ERROR unrelated java.sql.SQLException: ORA-00054 busy\n");
        focused.append(noise+"ERROR Pedido 900002 possui produtos sem familia: [11001, 11002, 11003]\nINFO end\n"
                +"ERROR ORA-20101: A quantidade entregue não pode ser maior que a quantidade negociada. Nota = 900003 Produto = 12001 Qtd Entregue = 24 Qtd Neg = 12\n"
                +"ORA-06512: em TESTE.TRG_UPT_TGFITE, line 734\nORA-06512: em TESTE.TRG_INC_TGFVAR, line 181\nINFO end\n");
        IncrementalLogCollector.Result focusedResult=focused.tick(false);
        require(focusedResult.bytesRead>65536&&focusedResult.bytesRead<=2097152,"Focused bounded larger read");
        require(focusedResult.lagBytes==0&&focusedResult.filtered==20000,"Focused backlog and discarded noise counters");
        require(focused.events.size()==2&&"PRODUCT_FAMILY_MISSING".equals(focused.events.get(0).category)
                &&"DELIVERED_QTY".equals(focused.events.get(1).category),"Exact family and quantity cases captured after noise");
        require(focused.events.get(1).logExcerpt.contains("TRG_INC_TGFVAR"),"Trigger chain retained");
        focused.append("ERROR unusual failure\nat br.com.zaya.skala.ParticionarPedidosAction.doAction\nINFO end\n");focused.tick(false);
        require(focused.events.size()==3,"Unclassified Skala stack retained");
        Fixture warnings=new Fixture();warnings.focused=true;
        warnings.append("2026-10-16 15:16:21,000 WARN aviso comum\nINFO end\n"
                +"2026-10-16 15:16:22,000 WARN Particionamento aviso sem exceção\nPedido 900002 possui produtos sem familia: [11001, 11002, 11003]\nINFO end\n"
                +"2026-10-16 15:16:23,000 WARN Particionamento falhou\nbr.com.sankhya.modelcore.MGEModelException: Pedido 900002 possui produtos sem familia: [11001, 11002, 11003]\n"
                +"Caused by: java.lang.IllegalStateException: produtos sem familia\nat br.com.zaya.skala.ParticionarPedidosAction.doAction\nINFO end\n"
                +"2026-10-16 15:16:24,000 WARN Particionamento falhou\nbr.com.sankhya.modelcore.MGEModelException: ORA-20101: A quantidade entregue não pode ser maior que a quantidade negociada\n"
                +"at oracle.jdbc.driver.T4CTTIoer11.processError\nINFO end\n");
        warnings.tick(false);
        require(warnings.events.size()==2,"Only focused WARN records containing an actual exception become incidents");
        require("PRODUCT_FAMILY_MISSING".equals(warnings.events.get(0).category)&&"DELIVERED_QTY".equals(warnings.events.get(1).category),"WARN business errors classified");
        require(!warnings.events.get(1).exceptionType.endsWith("processError"),"Stack method must not overwrite exception class");
        Fixture wrapped=new Fixture();wrapped.focused=true;
        String prefix="2026-10-16 16:50:00,015 ERROR [stderr] (worker-1) ";
        StringBuilder trace=new StringBuilder(prefix+"br.com.sankhya.modelcore.MGEModelException: A quantidade entregue não pode ser maior que a quantidade negociada\n");
        trace.append(prefix+"\n");
        for(int i=0;i<30;i++)trace.append(prefix+"\tat br.com.zaya.skala.ParticionarPedidosAction.run(ParticionarPedidosAction.java:100)\n");
        trace.append(prefix+"Caused by: java.sql.SQLException: ORA-20101: Nota = 900003 Produto = 12001 Qtd Entregue = 24 Qtd Neg = 12\n");
        trace.append(prefix+"ORA-06512: em TESTE.TRG_UPT_TGFITE, line 734\n");
        trace.append(prefix+"ORA-06512: em TESTE.TRG_INC_TGFVAR, line 181\n");
        trace.append("2026-10-16 16:50:01,000 INFO done\n");wrapped.append(trace.toString());wrapped.tick(false);
        require(wrapped.events.size()==1,"Timestamped stderr stack must form one incident, not one event per frame");
        String excerpt=wrapped.events.get(0).logExcerpt;
        require(excerpt.contains("quantidade entregue")&&excerpt.contains("Caused by:")&&excerpt.contains("TRG_UPT_TGFITE")
                &&excerpt.contains("TRG_INC_TGFVAR")&&excerpt.length()<=2000,"Keep error message and late cause/trigger chain within bounds");
        Fixture orphan=new Fixture();orphan.focused=true;orphan.append(prefix+"\tat br.com.zaya.skala.ParticionarPedidosAction.run\nINFO done\n");orphan.tick(false);
        require(orphan.events.isEmpty(),"Orphan stack frame must not masquerade as complete incident");
        System.out.println("Scheduled log checks PASS: baseline, ERROR filter, partial lines, durable retry, identity, rotation, bounded reads, backpressure, redaction, self-noise");
    }
}
