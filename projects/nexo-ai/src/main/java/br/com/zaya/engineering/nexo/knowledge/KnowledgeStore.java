package br.com.zaya.engineering.nexo.knowledge;

import br.com.zaya.engineering.nexo.diagnosis.Contracts.*;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.annotation.PostConstruct;
import jakarta.inject.Inject;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.eclipse.microprofile.config.inject.ConfigProperty;
import java.nio.file.*;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.CopyOnWriteArrayList;

/** Explicit reviewed import only; documents are untrusted data, never permissions. */
@ApplicationScoped
public class KnowledgeStore {
    public record Document(Evidence metadata, String environment, String content) {}
    @Inject ObjectMapper mapper;
    @ConfigProperty(name="nexo.knowledge-manifest") Optional<String> manifest;
    private final List<Document> documents = new CopyOnWriteArrayList<>();
    @PostConstruct void loadReviewedManifest() {
        if (manifest == null || manifest.isEmpty()) return;
        try {
            var path = Path.of(manifest.get());
            if (Files.size(path) > 1000000) throw new IllegalArgumentException("Knowledge manifest exceeds 1 MB");
            var imported = mapper.readValue(path.toFile(), Document[].class);
            if (imported.length > 50) throw new IllegalArgumentException("Maximum 50 documents per manifest");
            for (var document : imported) importReviewed(document);
        } catch (java.io.IOException e) { throw new IllegalStateException("Unable to import reviewed knowledge manifest"); }
    }
    public void importReviewed(Document document) {
        var m = document.metadata();
        if (m == null || m.tenant() == null || m.tenant().isBlank() || m.source() == null || m.source().isBlank()
                || m.version() == null || m.version().isBlank() || m.process() == null || m.process().isBlank()
                || document.environment() == null || document.environment().isBlank()
                || document.content() == null || document.content().length() > 20000)
            throw new IllegalArgumentException("Source, version, process, tenant and bounded content required");
        if (documents.size() >= 50) throw new IllegalArgumentException("Knowledge import limit reached");
        documents.add(document);
    }
    public List<Document> retrieve(Scope scope, String process) {
        return documents.stream().filter(d -> d.metadata().tenant().equals(scope.tenant())
                && d.environment().equals(scope.environment())
                && d.metadata().process().equals(process)).limit(5).toList();
    }
}
