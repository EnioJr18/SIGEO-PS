import { Link, useLocation } from "react-router-dom";

export default function DocumentosLegais() {
  const privacidade = useLocation().pathname === "/privacidade";

  return (
    <article className="mx-auto max-w-3xl space-y-7 px-4 py-12 text-slate-700">
      <p
        className="rounded-xl border border-amber-300 bg-amber-50 p-4 font-semibold text-amber-950"
        role="status"
      >
        Rascunho informativo em revisão. Este texto ainda não foi aprovado para
        publicação como documento jurídico.
      </p>
      <h1 className="text-3xl font-extrabold text-slate-900">
        {privacidade ? "Política de Privacidade" : "Termos de Serviço"} —
        rascunho
      </h1>
      {privacidade ? (
        <>
          <section>
            <h2 className="text-xl font-bold">Dados usados no serviço</h2>
            <p>
              O cadastro utiliza nome de usuário, e-mail e senha. A senha é
              armazenada como hash. Participantes podem informar preferências e
              localização aproximada para receber recomendações. Inscrições,
              avaliações e solicitações de encerramento são registradas para
              operar essas funções.
            </p>
          </section>
          <section>
            <h2 className="text-xl font-bold">Compartilhamento funcional</h2>
            <p>
              Organizadores recebem os dados necessários para administrar
              inscrições em seus eventos. Recursos de IA podem enviar dados
              relacionados à solicitação ao provedor Gemini. A interface utiliza
              armazenamento local do navegador para manter a sessão autenticada.
            </p>
          </section>
          <section>
            <h2 className="text-xl font-bold">Controle do titular</h2>
            <p>
              O perfil permite revisar e editar dados, preferências e solicitar
              análise de encerramento. O encerramento pode exigir análise
              administrativa; o pedido não causa exclusão imediata. Critérios
              jurídicos, prazos de retenção e canal formal de contato dependem
              de validação antes da publicação.
            </p>
          </section>
        </>
      ) : (
        <>
          <section>
            <h2 className="text-xl font-bold">Uso da plataforma</h2>
            <p>
              O SIGEO-PS reúne projetos sociais, inscrições e avaliações.
              Organizadores administram seus eventos e participantes acompanham
              suas inscrições. Eventos podem ter vagas limitadas e lista de
              espera.
            </p>
          </section>
          <section>
            <h2 className="text-xl font-bold">Conteúdo e participação</h2>
            <p>
              Informações dos eventos são fornecidas por seus organizadores.
              Avaliações devem refletir experiências reais e seguir as regras de
              elegibilidade. O chatbot e as recomendações servem de apoio à
              exploração dos projetos.
            </p>
          </section>
          <section>
            <h2 className="text-xl font-bold">Revisão pendente</h2>
            <p>
              Responsabilidades legais, condições definitivas de uso, vigência e
              versão do documento ainda precisam de revisão e aprovação antes de
              um aceite formal.
            </p>
          </section>
        </>
      )}
      <nav
        className="flex flex-wrap gap-5 border-t border-slate-200 pt-6"
        aria-label="Documentos e navegação"
      >
        <Link
          className="font-semibold text-blue-700 underline"
          to="/privacidade"
        >
          Privacidade
        </Link>
        <Link className="font-semibold text-blue-700 underline" to="/termos">
          Termos
        </Link>
        <Link className="font-semibold text-blue-700 underline" to="/">
          Início
        </Link>
      </nav>
    </article>
  );
}
